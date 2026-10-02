// SPDX-License-Identifier: MIT
// Original synthetic RPG Maker 2000 fixture. No RTP or third-party game data.
#include <lcf/ldb/reader.h>
#include <lcf/lmu/reader.h>
#include <lcf/lmt/reader.h>
#include <lcf/lsd/reader.h>
#include <lcf/rpg/terrain.h>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <dirent.h>
#include <cerrno>
#include <fstream>
#include <lcf/encoder.h>

extern "C" int main(int argc, char** argv) {
    if (argc < 3) return 2;
    std::string directory = argv[2];
    if (std::string(argv[1]) == "yume-info") {
        lcf::Encoder encoder("932");
        std::string japanese="\x82\xe4\x82\xdf\x82\xc9\x82\xc1\x82\xab";
        auto original=japanese; encoder.Encode(japanese);
        if (!encoder.IsOk() || japanese != u8"ゆめにっき") return 10;
        encoder.Decode(japanese); if (japanese != original) return 11;
        std::puts("NATIVE_CP932_ROUNDTRIP_OK");
        auto tree=lcf::LMT_Reader::Load(directory+"/RPG_RT.lmt","932");
        auto db=lcf::LDB_Reader::Load(directory+"/RPG_RT.ldb","932");
        if (!tree || !db) return 12;
        const auto& start=tree->start;
        std::printf("YUME_START map=%d x=%d y=%d actors=%zu title=%s\n",start.party_map_id,start.party_x,start.party_y,db->actors.size(),db->system.title_name.c_str());
        char mapfile[32];std::snprintf(mapfile,sizeof mapfile,"/Map%04d.lmu",argc>3?std::atoi(argv[3]):start.party_map_id);
        auto map=lcf::LMU_Reader::Load(directory+mapfile,"932");if(!map)return 13;
        auto initial=lcf::LMU_Reader::Load(directory+"/Map0002.lmu","932");
        if(initial)for(const auto& event:initial->events)for(const auto& page:event.pages)for(const auto& command:page.event_commands)
            if(command.code==10810){std::printf("YUME_INITIAL_TELEPORT");for(auto v:command.parameters)std::printf(" %d",v);std::puts("");}
        for(const auto& event:map->events){
            std::printf("YUME_EVENT id=%d x=%d y=%d name=%s\n",event.ID,event.x,event.y,event.name.c_str());
            if(event.ID==1 || event.ID==10)for(const auto& page:event.pages){
                std::printf("YUME_PAGE event=%d trigger=%d layer=%d commands=%zu\n",event.ID,page.trigger,page.layer,page.event_commands.size());
                for(const auto& command:page.event_commands){std::printf("YUME_COMMAND code=%d params=",command.code);for(auto v:command.parameters)std::printf("%d,",v);std::puts("");}
            }
            for(const auto& page:event.pages)for(const auto& command:page.event_commands)
                if(command.code==static_cast<int>(lcf::rpg::EventCommand::Code::OpenSaveMenu))std::printf("YUME_SAVE_EVENT id=%d\n",event.ID);
        }
        return 0;
    }
    if (std::string(argv[1]) == "yume-save") {
        auto save=lcf::LSD_Reader::Load(directory,"932"); if(!save)return 14;
        const auto& p=save->party_location;
        std::printf("YUME_SAVE_SUMMARY map=%d x=%d y=%d actors=%zu steps=%d\n",p.map_id,p.position_x,p.position_y,save->inventory.party.size(),save->inventory.steps);
        if(p.map_id!=3 || save->inventory.party.empty())return 15;
        std::puts("YUME_SAVE_VALIDATED"); return 0;
    }
    if (std::string(argv[1]) == "make") {
        lcf::rpg::Database db;
        lcf::rpg::Actor actor; actor.ID=1; actor.name="Native Hero";
        actor.character_name="Hero"; actor.Setup(false);
        actor.parameters.maxhp.assign(50,20); db.actors.push_back(actor);
        lcf::rpg::Chipset chip; chip.ID=1; chip.name="Original tiles"; chip.chipset_name="Tiles";
        db.chipsets.push_back(chip);
        lcf::rpg::Terrain terrain; terrain.ID=1; terrain.name="Floor"; db.terrains.push_back(terrain);
        db.system.title_name="Title"; db.system.system_name="FixtureSystem";
        auto& t=db.terms;
        t.new_game="New game";t.load_game="Continue";t.exit_game="Exit";
        t.command_item="Items";t.command_skill="Skills";t.menu_equipment="Equipment";
        t.menu_save="Save";t.menu_quit="Quit";t.gold="G";t.normal_status="Normal";
        t.lvl_short="Lv";t.hp_short="HP";t.sp_short="SP";
        t.save_game_message="Save native fixture";t.load_game_message="Load native fixture";
        t.file="File";t.exit_game_message="Return to title?";t.yes="Yes";t.no="No";
        lcf::rpg::TreeMap tree;
        lcf::rpg::MapInfo info; info.ID=1;info.name="Native fixture map";
        info.type=lcf::rpg::TreeMap::MapType_map;info.save=lcf::rpg::MapInfo::TriState_allow;
        tree.maps.push_back(info);tree.tree_order={1};tree.start.party_map_id=1;
        tree.start.party_x=5;tree.start.party_y=5;
        lcf::rpg::Map map;map.width=20;map.height=15;
        map.lower_layer.assign(300,5000);map.upper_layer.assign(300,10000);
        bool ok=lcf::LDB_Reader::Save(directory+"/RPG_RT.ldb",db,"windows-1252")
            &&lcf::LMT_Reader::Save(directory+"/RPG_RT.lmt",tree,lcf::EngineVersion::e2k,"windows-1252")
            &&lcf::LMU_Reader::Save(directory+"/Map0001.lmu",map,lcf::EngineVersion::e2k,"windows-1252");
        if (!ok) return 3;
        DIR* d=opendir(directory.c_str());if (!d) return 6;
        errno=0;while(auto* entry=readdir(d))std::printf("FIXTURE_DIRENT type=%u name=%s\n",entry->d_type,entry->d_name);
        std::printf("FIXTURE_DIRENT_END errno=%d\n",errno);closedir(d);
        std::ifstream image(directory+"/Title/Title.png",std::ios::binary);
        for(int attempt=0;attempt<2;++attempt){
            unsigned char magic[8]={};image.read(reinterpret_cast<char*>(magic),8);
            std::printf("FIXTURE_IMAGE_READ attempt=%d count=%lld pos=%lld state=%d magic=",attempt,static_cast<long long>(image.gcount()),static_cast<long long>(image.tellg()),static_cast<bool>(image));
            for(auto b:magic)std::printf("%02x",b);std::printf(" errno=%d\n",errno);
            image.seekg(0);std::printf("FIXTURE_IMAGE_SEEK state=%d errno=%d\n",static_cast<bool>(image),errno);
        }
        std::puts("FIXTURE_NATIVE_GENERATED");return 0;
    }
    if (std::string(argv[1]) == "inspect" && argc==5) {
        auto save=lcf::LSD_Reader::Load(directory,"windows-1252");
        if (!save) {std::puts("FIXTURE_SAVE_PARSE_FAIL");return 4;}
        const auto& p=save->party_location;
        std::printf("FIXTURE_SAVE map=%d x=%d y=%d actors=%zu steps=%d\n",
            p.map_id,p.position_x,p.position_y,save->inventory.party.size(),save->inventory.steps);
        if (p.map_id!=1 || p.position_x!=std::atoi(argv[3]) || p.position_y!=std::atoi(argv[4])
                || save->inventory.party.size()!=1 || save->inventory.party[0]!=1) return 5;
        std::printf("FIXTURE_SAVE_ALLOW %d\n",save->system.save_allowed);
        std::puts("FIXTURE_SAVE_VALIDATED");return 0;
    }
    return 2;
}
