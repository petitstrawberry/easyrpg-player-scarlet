// Deliberately uses the standard-library surface required by Player/liblcf.
#include <string>
#include <vector>
#include <chrono>
#include <thread>
int main() {
    std::vector<std::string> values{"Scarlet native"};
    std::this_thread::sleep_for(std::chrono::milliseconds(1));
    return values.front().empty();
}
