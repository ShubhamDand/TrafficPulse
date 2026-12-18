#include "lane.hpp"
#include <nlohmann/json.hpp>
#include <fstream>
#include <iostream>
using json=nlohmann::json;
int main(int argc,char** argv) try {
    if(argc!=3) throw std::runtime_error("Usage: pulse plan.json result.json");
    json p=json::parse(std::ifstream(argv[1]));
    auto integer=[&](const char* key,int lo,int hi){
        auto a=p.at(key);
        if(!a.is_number_integer() || a<lo || a>hi) throw std::runtime_error(key);
        return a.get<int>();
    };
    int n=integer("size",2,30), d=integer("spacing",6,100), T=integer("seconds",60,3600);
    int V=integer("max_speed",1,d-1), C=integer("cycle",40,180);
    int G=integer("green",15,C-25), O=integer("offset",0,C-1), P=integer("progression",0,C-1);
    int seed=integer("seed",0,1000000000), threads=integer("threads",1,128);
    double slow=p.at("slowdown").get<double>();
    auto rates=p.at("rates").get<std::vector<double>>();
    bool replay=p.at("replay").get<bool>();
    if(rates.size()!=4 || slow<0 || slow>=1) throw std::runtime_error("invalid demand or slowdown");
    for(double r:rates) if(r<0 || r>1) throw std::runtime_error("invalid arrival probability");
    std::vector<Lane> lanes;
    for(int i=0;i<4*n;i++) lanes.emplace_back(seed+i);
    json frames=json::array();
    // Independent straight lanes, opposite directions have separate cells.
    for(int t=0;t<T;t++){
        #pragma omp parallel for num_threads(threads) schedule(static) if(threads>1)
        for(int i=0;i<4*n;i++)
            lanes[i].step(t,i,n,d,V,slow,rates[i/n],C,G,O,P);
        if(replay){
            json frame=json::array();
            for(int i=0;i<4*n;i++) for(auto car:lanes[i].cars)
                frame.push_back({i,car.id,car.x,car.speed});
            frames.push_back(std::move(frame));
        }
    }
    long long demand=0,done=0,delay=0,travel=0,stops=0;
    for(auto& l:lanes){
        demand+=l.requested; done+=l.completed; delay+=l.delay; travel+=l.travel; stops+=l.stops;
    }
    std::ofstream out(argv[2]);
    out<<json{{"demand",demand},{"completed",done},{"delay",delay},{"travel",travel},
              {"stops",stops},{"frames",std::move(frames)}}<<std::endl;
    if(!out) throw std::runtime_error("result write failed");
    return 0;
} catch(const std::exception& e){ std::cerr<<e.what()<<std::endl; return 1; }
