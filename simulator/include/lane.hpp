#pragma once
#include <vector>
#include <random>
#include <algorithm>
#include <stdexcept>
struct Car { int id, x, speed, born; };
struct Lane {
    std::mt19937 rng, arrivals;
    std::vector<Car> cars, next;
    long long delay=0, stops=0, travel=0;
    int completed=0, requested=0;
    explicit Lane(unsigned seed): rng(seed), arrivals(seed+100000) {}
    double draw(){ return rng()/4294967296.0; }
    // Cars ordered front to back. Crossing is a boundary between cells.
    void step(int t,int lane,int n,int spacing,int vmax,double slow,double rate,
              int cycle,int green,int offset,int progression){
        int axis=lane/n, line=lane%n, end=(n+1)*spacing;
        bool reverse=axis%2;
        if(arrivals()/4294967296.0<rate) ++requested;
        int queued=requested-completed-int(cars.size());
        if(queued && (cars.empty() || cars.back().x>0)){
            cars.push_back({requested-queued,0,0,t});
            --queued;
        }
        delay+=queued;
        next.clear();
        int leader=end+vmax;
        for(auto car:cars){
            int v=std::min({vmax,car.speed+1,leader-car.x-1});
            leader=car.x;
            int k=car.x/spacing+1;
            if(k<=n && car.x+v>=k*spacing){
                int index=reverse?n-k:k-1;
                int phase=((t-offset-progression*(index+line))%cycle+cycle)%cycle;
                bool go=axis<2 ? phase<green : phase>=green+5 && phase<cycle-5;
                if(!go) v=k*spacing-car.x-1;
            }
            if(draw()<slow && v>0) --v;
            delay+=v==0;
            stops+=v==0 && car.speed>0;
            car.speed=v;
            car.x+=v;
            if(car.x>=end){ ++completed; travel+=t+1-car.born; }
            else next.push_back(car);
        }
        cars.swap(next);
    }
};
