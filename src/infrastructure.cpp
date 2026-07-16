#include "infrastructure.h"

namespace QuantSim {
Logger::Level Logger::currentLevel = Logger::Level::INFO;
std::mutex Logger::m;
}
