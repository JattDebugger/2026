#pragma once
#include <string>
#include <iostream>
#include <chrono>
#include <unordered_map>
#include <mutex>
#include <atomic>

namespace QuantSim {
class Logger {
public:
    enum class Level { INFO, WARN, ERROR, DEBUG };
    static void setLevel(Level lvl) { currentLevel = lvl; }
    template<typename... Args>
    static void log(Level lvl, Args... args) {
        if (lvl <= currentLevel) {
            std::lock_guard<std::mutex> lock(m);
            (std::cout << ... << args) << "\n";
        }
    }
private:
    static Level currentLevel;
    static std::mutex m;
};

class Config {
public:
    static Config& getInstance() {
        static Config instance;
        return instance;
    }
    void setParameter(const std::string& key, double value) { params[key] = value; }
    double getParameter(const std::string& key, double defaultVal = 0.0) {
        auto it = params.find(key);
        return it != params.end() ? it->second : defaultVal;
    }
private:
    Config() = default;
    std::unordered_map<std::string, double> params;
};

class Analytics {
public:
    void recordTrade(double price, uint64_t quantity) {
        totalVolume += quantity;
        totalValue += (price * static_cast<double>(quantity));
    }
    double getVwap() const {
        return totalVolume > 0 ? (totalValue / static_cast<double>(totalVolume)) : 0.0;
    }
private:
    uint64_t totalVolume = 0;
    double totalValue = 0.0;
};
}
