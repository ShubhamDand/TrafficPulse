#include <nlohmann/json.hpp>
#include <iostream>
#include <cmath>
#include <omp.h>
using json = nlohmann::json;

int main() try {
    json request;
    std::cin >> request;
    const auto& paths = request.at("paths");
    const int departure = request.at("departure");
    std::vector<json> results(paths.size());
    #pragma omp parallel for num_threads(4) schedule(dynamic)
    for(int i=0; i<static_cast<int>(paths.size()); ++i) {
        double drive=0, wait=0;
        json signals=json::array();
        for(const auto& edge : paths[i]) {
            drive += edge.at(0).get<double>();
            if(edge.at(1).is_null()) continue;
            int start=edge.at(1);
            double phase=std::fmod(departure+drive+wait+70-start,70);
            double delay=phase<30 ? 0 : 70-phase;
            signals.push_back({edge.at(2),drive+wait,delay});
            wait+=delay;
        }
        results[i]={{"drive",drive},{"wait",wait},{"total",drive+wait},{"signals",signals}};
    }
    std::cout << json(results);
} catch(const std::exception& e) {
    std::cerr << e.what();
    return 1;
}
