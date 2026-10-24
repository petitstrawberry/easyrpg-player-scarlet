// SPDX-License-Identifier: MIT
// Display adapter, using ScarletUI's existing SWS and SGFX paint backends.
// Player still draws RPG Maker's small framebuffer; the backend scales it.
mod audio;
mod presentation;
use presentation::present_error;
use scarlet_ui_core::{buffer::Buffer, color::Color, element::{Element, LayoutConstraints, UpdateResult},
    event::{Event, FocusEvent, Phase, WindowEvent}, geometry::{Point, Rect, Size},
    platform::{PlatformWindow, WindowDecoration, WindowPlacement},
    renderer::{BackendFrame, CpuPaintBackend, PaintBackend, PaintContext, RendererBackendKind},
    view::View, views::{Spacer, Window, WindowContentLayout}};
use scarlet_ui_platform_sws::SWSPlatformWindow;
use std::{collections::VecDeque, ffi::{c_char, CStr}, sync::Arc, time::{Duration, Instant}};

#[repr(C)]
#[derive(Clone, Copy, Default)]
pub struct UiEvent { kind: u32, code: u32, value: i32 }

pub struct Ui {
    window: SWSPlatformWindow,
    backend: Option<Box<dyn PaintBackend>>,
    input: sws_client::EventReceiver,
    events: VecDeque<UiEvent>,
    source: Arc<Buffer>,
    fallback: Option<Buffer>,
    size: Size,
    scale: u32,
    viewport: Rect,
    chrome: Box<dyn Element>,
    title: String,
    fullscreen: bool,
    frame_pacing: bool,
    frame_ready: bool,
    failed: bool,
    trace_input: bool,
    frames: u64,
    upload_bytes: u64,
    started: Instant,
    paint_time: Duration,
}

impl Ui {
    fn decoration(&self) -> WindowDecoration {
        if self.fullscreen {WindowDecoration::NONE} else {WindowDecoration::CUSTOM}
    }
    fn rebuild_chrome(&mut self) {
        let view = Window::new(self.title.clone(), Spacer::new())
            .app_id("org.easyrpg.Player").size(self.size).background_color(Color::BLACK)
            .shadow(false);
        // Keep the standard control state across resize/title changes. The
        // frame is hidden while fullscreen, rather than replacing its tree.
        if matches!(self.chrome.update(&view), UpdateResult::Replaced) {self.chrome = view.create_element();}
        self.chrome.layout(LayoutConstraints::tight(self.size.width, self.size.height));
        let layout = WindowContentLayout::for_decoration(self.decoration());
        println!("SCARLET_UI_CHROME decorated={} title={:?} content_offset={:.0},{:.0} decoration_size={:.0},{:.0} corner_radius={} transparent_surface=true",
            !self.fullscreen, self.title, layout.offset().x, layout.offset().y,
            layout.decoration_size().width, layout.decoration_size().height, view.get_corner_radius());
    }
    fn fullscreen_changed(&mut self, fullscreen: bool) {
        self.fullscreen = fullscreen;
        self.rebuild_chrome();
        self.update_viewport();
        println!("SCARLET_UI_FULLSCREEN fullscreen={fullscreen}");
        self.events.push_back(UiEvent {kind: 4, value: fullscreen as i32, code: 0});
    }
    fn window_action(&mut self, action: WindowEvent) {
        println!("SCARLET_UI_WINDOW_ACTION {action:?}");
        let result = match action {
            WindowEvent::CloseRequested => {
                self.events.push_back(UiEvent {kind: 2, ..Default::default()}); return;
            }
            WindowEvent::MaximizeRequested => self.window.maximize(),
            WindowEvent::RestoreRequested => self.window.restore(),
            WindowEvent::MinimizeRequested => self.window.minimize(),
            WindowEvent::MoveRequested => self.window.request_move(),
        };
        if let Err(error) = result {eprintln!("SCARLET_UI_WINDOW_ACTION_FAILED {action:?} {error:?}");}
    }
    fn update_geometry(&mut self) {
        let size = self.window.size();
        let scale = self.window.output_scale_milli();
        if size != self.size || scale != self.scale {
            self.size = size;
            self.scale = scale;
            self.backend.as_mut().unwrap().resize(size, scale);
            self.rebuild_chrome();
            self.update_viewport();
        }
    }
    fn update_viewport(&mut self) {
        let layout = WindowContentLayout::for_decoration(self.decoration());
        let area = Size::new((self.size.width-layout.decoration_size().width).max(1.0),
            (self.size.height-layout.decoration_size().height).max(1.0));
        let factor = (area.width / self.source.width() as f32)
            .min(area.height / self.source.height() as f32);
        let width = self.source.width() as f32 * factor;
        let height = self.source.height() as f32 * factor;
        self.viewport = Rect::from_xywh(layout.offset().x+(area.width-width)/2.0,
            layout.offset().y+(area.height-height)/2.0, width, height);
        println!("SCARLET_UI_VIEWPORT source={}x{} target={}x{} rect={:.3},{:.3},{:.3},{:.3} scale_milli={} fullscreen={}",
            self.source.width(), self.source.height(), self.size.width, self.size.height,
            self.viewport.origin.x, self.viewport.origin.y, width, height, self.scale, self.fullscreen);
    }
    fn pump(&mut self) {
        let mut configured_size = None;
        while let Some(event) = self.window.poll_event() {
            match event {
                Event::Quit => self.events.push_back(UiEvent {kind: 2, ..Default::default()}),
                Event::Focus(FocusEvent::Lost) => {
                    self.chrome.handle_event(&event, Phase::Target);
                    self.events.push_back(UiEvent {kind: 3, ..Default::default()});
                }
                Event::Resize {width,height} => configured_size = Some((width,height)),
                Event::FrameReady {..} => self.frame_ready = true,
                Event::FullscreenConfigure {width,height,fullscreen} => {
                    // The combined event replaces separate state/resize events.
                    // Acknowledge its backing extent in this pump before paint;
                    // otherwise SWS keeps the old transition frame indefinitely.
                    self.fullscreen_changed(fullscreen);
                    configured_size = Some((width,height));
                }
                Event::FullscreenChanged {fullscreen} => self.fullscreen_changed(fullscreen),
                Event::Window(action) => self.window_action(action),
                Event::Mouse(_) | Event::Focus(_) => {
                    // Existing Window handles hit testing, hover, close,
                    // maximize/restore, minimize and titlebar dragging.
                    if !self.fullscreen {
                        self.chrome.handle_event(&event, Phase::Target);
                        if let Some(action) = self.chrome.take_window_action() {self.window_action(action);}
                    }
                }
                _ => {}
            }
        }
        // Configure changes the managed extent; resize acknowledges it and
        // replaces the SWS backing allocation before a new SGFX target is used.
        if let Some((width,height)) = configured_size {
            if let Err(error) = self.window.apply_resize(width,height) {
                eprintln!("SCARLET_UI_CONFIGURE_FAILED {error:?}");
                self.failed = true;
            } else {
                // Like the standard runner, a configure grants a replacement
                // frame even while a callback for the old backing is pending.
                self.frame_ready = true;
            }
        }
        // An independent subscription preserves physical keys (including the
        // keypad and standalone modifiers) that the widget key enum omits.
        while let Some(event) = self.input.poll_event() {
            if let sws_client::Event::Input(input) = event {
                if input.type_ == 1 && input.code < 256 {
                    if self.trace_input {println!("SCARLET_UI_KEY code={} value={}",input.code,input.value);}
                    self.events.push_back(UiEvent {kind: 1, code: input.code as u32, value: input.value});
                }
            }
        }
        self.update_geometry();
    }
}

// This fixed Window + Spacer tree needs no application event loop: Player owns
// timing. Paint the standard render objects, using their layout and overlays.
fn paint_chrome<'a>(element: &'a dyn Element, ctx: &mut PaintContext<'a>, origin: Point) {
    let absolute = Point::new(origin.x+element.position().x, origin.y+element.position().y);
    if let Some(object) = element.render_object() {object.paint(ctx, absolute);}
    let clip = element.render_object().and_then(|object|object.clip_bounds(absolute));
    if let Some((rect,radius)) = clip {ctx.push_rounded_clip(rect,radius);}
    for child in element.children() {paint_chrome(child.as_ref(), ctx, absolute);}
    if let Some(object) = element.render_object() {object.paint_overlay(ctx, absolute);}
    if clip.is_some() {ctx.pop_clip();}
}


#[unsafe(no_mangle)]
pub extern "C" fn ep_scarlet_ui_open(width: u32, height: u32, fullscreen: i32) -> *mut Ui {
    if width == 0 || height == 0 || width > 4096 || height > 4096 { return std::ptr::null_mut(); }
    let result = (|| -> scarlet_ui_core::error::Result<Ui> {
        let title = "EasyRPG Player".to_string();
        let layout = WindowContentLayout::for_decoration(WindowDecoration::CUSTOM);
        let mut window = SWSPlatformWindow::create_with_type_and_menu_and_policies("org.easyrpg.Player", &title,
            Size::new(width as f32 * 2.0+layout.decoration_size().width,
                height as f32 * 2.0+layout.decoration_size().height),
            0, "", true, true, false, WindowPlacement::Default)?;
        let input = window.connection().subscribe_window_events(window.surface_id());
        let backend = window.take_paint_backend()?.unwrap_or_else(|| Box::new(
            CpuPaintBackend::new(window.size(), window.output_scale_milli(), Color::BLACK)));
        let size = window.size();
        let scale = window.output_scale_milli();
        let renderer = window.renderer_backend();
        println!("SCARLET_UI_OPEN renderer={renderer:?} compositor={:?} source={}x{}",window.compositor_backend(),width,height);
        window.set_fullscreen(fullscreen != 0)?;
        let frame_pacing = window.frame_callbacks_supported() && window.request_frame().is_ok();
        let mut ui = Ui {window, backend: Some(backend), input, events: VecDeque::new(),
            source: Arc::new(Buffer::from_dimensions(width,height)), fallback: None, size, scale,
            viewport: Rect::from_xywh(0.0,0.0,size.width,size.height), fullscreen: fullscreen != 0,
            chrome: Window::new(title.clone(), Spacer::new()).create_element(), title,
            frame_pacing, frame_ready: !frame_pacing,
            failed: false, trace_input: std::env::var("EASYRPG_SCARLET_UI_TRACE_INPUT").as_deref() == Ok("1"),
            frames: 0, upload_bytes: 0, started: Instant::now(), paint_time: Duration::ZERO};
        ui.rebuild_chrome();
        ui.update_viewport();
        let measured = scarlet_ui_core::graphics::measure_text_sized("EasyRPG Player", 14.0);
        println!("SCARLET_UI_APP_TITLE_FONT app=EasyRPG Player measured={}x{}", measured.0, measured.1);
        Ok(ui)
    })();
    match result {
        Ok(ui) => Box::into_raw(Box::new(ui)),
        Err(error) => {eprintln!("SCARLET_UI_OPEN_FAILED {error:?}");std::ptr::null_mut()}
    }
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn ep_scarlet_ui_poll(ui: *mut Ui, output: *mut UiEvent) -> i32 {
    let (Some(ui), Some(output)) = (unsafe {ui.as_mut()}, unsafe {output.as_mut()}) else {return -1};
    if ui.failed { *output = UiEvent {kind: 2, value: -1, code: 0}; return 1; }
    ui.pump();
    match ui.events.pop_front() {Some(event) => {*output = event;1},None => 0}
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn ep_scarlet_ui_present(ui: *mut Ui, pixels: *const u8,
    width: u32, height: u32, pitch: u32) -> i32 {
    let Some(ui) = (unsafe {ui.as_mut()}) else {return -1};
    if ui.failed || pixels.is_null() || width == 0 || height == 0 || width > 4096 || height > 4096
        || pitch < width*4 {return -1;}
    ui.pump();
    if ui.failed {return -1;}
    // Keep Player's simulation/input clock running, but don't enter a blocking
    // buffer wait while a native configure still needs to be acknowledged.
    if ui.frame_pacing && !ui.frame_ready {return 0;}
    if ui.source.width() != width || ui.source.height() != height {
        ui.source = Arc::new(Buffer::from_dimensions(width,height));
        ui.update_viewport();
    }
    let start = Instant::now();
    let target = Arc::get_mut(&mut ui.source).unwrap().as_mut_slice();
    // Copy only the unscaled BGRA framebuffer; force opacity for RGBx pixman.
    for y in 0..height as usize {
        for x in 0..width as usize {
            target[y*width as usize+x] = unsafe {pixels.add(y*pitch as usize+x*4).cast::<u32>().read_unaligned()} | 0xff000000;
        }
    }
    let mut paint = PaintContext::new();
    // Match ScarletUI's walk_and_paint order: background, clipped children
    // (including the game), then the window overlay, then pop the clip.
    // Painting the border before the opaque framebuffer erased its curved
    // bottom edge. The entire content and overlay share the standard clip.
    let root = if ui.fullscreen {None} else {ui.chrome.render_object()};
    if let Some(object) = root {object.paint(&mut paint, Point::ZERO);}
    let clip = if ui.fullscreen {None}
        else {root.and_then(|object|object.clip_bounds(Point::ZERO))};
    if let Some((rect,radius)) = clip {paint.push_rounded_clip(rect,radius);}
    if !ui.fullscreen {
        for child in ui.chrome.children() {paint_chrome(child.as_ref(), &mut paint, Point::ZERO);}
    }
    if ui.window.renderer_backend() == RendererBackendKind::Sgfx {
        scarlet_ui_renderer_sgfx::paint_scaled_buffer(&mut paint, ui.viewport, Arc::clone(&ui.source));
    } else {
        // Explicit software fallback. GPU presentation never enters this loop.
        let (pw,ph) = ui.window.physical_size();
        if ui.fallback.as_ref().is_none_or(|buffer|buffer.width()!=pw || buffer.height()!=ph) {
            ui.fallback = Some(Buffer::from_dimensions(pw,ph));
        }
        let buffer = ui.fallback.as_mut().unwrap();
        buffer.clear(Color::BLACK);
        let output = buffer.as_mut_slice();
        let source = ui.source.as_slice();
        let ratio = ui.scale as f32 / 1000.0;
        let left = (ui.viewport.origin.x*ratio) as u32;
        let top = (ui.viewport.origin.y*ratio) as u32;
        let dw = (ui.viewport.size.width*ratio) as u32;
        let dh = (ui.viewport.size.height*ratio) as u32;
        for y in 0..dh { for x in 0..dw {
            let sx = x*width/dw; let sy = y*height/dh;
            output[((top+y)*pw+left+x)as usize]=source[(sy*width+sx)as usize];
        }}
        // Only the content rectangle is copied, so the fallback image cannot
        // cover the standard titlebar; the border is painted last below.
        paint.draw_buffer_rect_ref(Rect::from_xywh(left as f32/ratio, top as f32/ratio,
            dw as f32/ratio, dh as f32/ratio),
            Rect::from_xywh(left as f32, top as f32, dw as f32, dh as f32), buffer, 1.0);
    }
    if let Some(object) = root {object.paint_overlay(&mut paint, Point::ZERO);}
    if clip.is_some() {paint.pop_clip();}
    let clear = if ui.fullscreen {Color::BLACK} else {Color::TRANSPARENT};
    match ui.backend.as_mut().unwrap().render(&paint, clear, None, None) {
        Ok(BackendFrame::External) => {}
        Ok(BackendFrame::Cpu {buffer}) => ui.window.present(buffer),
        Err(error) => return present_error(&mut ui.failed, ui.frames, error),
    }
    if ui.frame_pacing {
        ui.frame_ready = false;
        if ui.window.request_frame().is_err() {
            ui.frame_pacing = false;
            ui.frame_ready = true;
        }
    }
    ui.frames += 1;
    ui.upload_bytes += u64::from(width)*u64::from(height)*4;
    ui.paint_time += start.elapsed();
    if ui.frames == 1 || ui.frames % 600 == 0 {
        println!("SCARLET_UI_FRAME frames={} renderer={:?} source_bytes={} total_source_bytes={} elapsed_ms={} paint_ms={}",
            ui.frames,ui.window.renderer_backend(),width*height*4,ui.upload_bytes,ui.started.elapsed().as_millis(),ui.paint_time.as_millis());
    }
    0
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn ep_scarlet_ui_fullscreen(ui: *mut Ui, fullscreen: i32) -> i32 {
    let Some(ui) = (unsafe {ui.as_mut()}) else {return -1};
    match ui.window.set_fullscreen(fullscreen != 0) {Ok(()) => 0,Err(e) => {eprintln!("SCARLET_UI_FULLSCREEN_FAILED {e:?}");-1}}
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn ep_scarlet_ui_resize(ui: *mut Ui, width: u32, height: u32) -> i32 {
    let Some(ui) = (unsafe {ui.as_mut()}) else {return -1};
    let layout = WindowContentLayout::for_decoration(ui.decoration());
    match ui.window.resize(width+layout.decoration_size().width as u32,
        height+layout.decoration_size().height as u32) {
        Ok(()) => {ui.update_geometry();0},Err(e) => {eprintln!("SCARLET_UI_RESIZE_FAILED {e:?}");-1}
    }
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn ep_scarlet_ui_title(ui: *mut Ui, title: *const c_char) {
    if let Some(ui) = unsafe {ui.as_mut()} {
        if !title.is_null() {
            let title = unsafe {CStr::from_ptr(title)}.to_string_lossy();
            let title = if title.contains("EasyRPG Player") {title.into_owned()}
                else if title.is_empty() {"EasyRPG Player".to_string()}
                else {format!("{title} - EasyRPG Player")};
            if ui.title != title {
                ui.title = title;
                ui.window.set_title(&ui.title);
                ui.rebuild_chrome();
            }
        }
    }
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn ep_scarlet_ui_close(ui: *mut Ui) {
    if !ui.is_null() {
        let mut ui = unsafe {Box::from_raw(ui)};
        if let Err(error) = ui.window.close() {eprintln!("SCARLET_UI_CLOSE_FAILED {error:?}");}
        drop(ui.backend.take());
        println!("SCARLET_UI_CLOSED frames={} renderer={:?} elapsed_ms={} paint_ms={} source_bytes_per_frame={}",
            ui.frames,ui.window.renderer_backend(),ui.started.elapsed().as_millis(),ui.paint_time.as_millis(),ui.source.width()*ui.source.height()*4);
    }
}
