// Read-only GPU metrics through AMD's ADLX SDK. No tuning APIs are used.
#include "SDK/ADLXHelper/Windows/Cpp/ADLXHelper.h"
#include "SDK/Include/IPerformanceMonitoring.h"
#include <chrono>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <thread>

using namespace adlx;
static ADLXHelper helper;

int main(int argc, char** argv) {
  const int count = argc > 1 ? std::atoi(argv[1]) : 36000;
  const auto status = helper.Initialize();
  if (!ADLX_SUCCEEDED(status)) {
    std::cout << "{\"error\":\"ADLX initialization failed\",\"status\":" << status << "}\n";
    return 1;
  }
  IADLXPerformanceMonitoringServicesPtr service;
  IADLXGPUListPtr gpus;
  IADLXGPUPtr gpu;
  IADLXGPUMetricsSupportPtr support;
  if (!ADLX_SUCCEEDED(helper.GetSystemServices()->GetPerformanceMonitoringServices(&service)) ||
      !ADLX_SUCCEEDED(helper.GetSystemServices()->GetGPUs(&gpus)) ||
      !ADLX_SUCCEEDED(gpus->At(gpus->Begin(), &gpu)) ||
      !ADLX_SUCCEEDED(service->GetSupportedGPUMetrics(gpu, &support))) {
    std::cout << "{\"error\":\"ADLX metric service unavailable\"}\n";
    return 2;
  }
  const char* name = nullptr;
  gpu->Name(&name);
  adlx_bool clock_supported=false, temp_supported=false, power_supported=false;
  support->IsSupportedGPUClockSpeed(&clock_supported);
  support->IsSupportedGPUTemperature(&temp_supported);
  support->IsSupportedGPUPower(&power_supported);
  for (int sample=0; sample<count; ++sample) {
    IADLXGPUMetricsPtr metrics;
    const auto result = service->GetCurrentGPUMetrics(gpu, &metrics);
    const double stamp = std::chrono::duration<double>(std::chrono::system_clock::now().time_since_epoch()).count();
    std::cout << std::fixed << std::setprecision(3) << "{\"timestamp\":" << stamp
              << ",\"gpu\":\"" << (name ? name : "unknown") << "\",\"clock_mhz\":";
    adlx_int clock=0;
    if (ADLX_SUCCEEDED(result) && clock_supported && ADLX_SUCCEEDED(metrics->GPUClockSpeed(&clock)))
      std::cout << clock;
    else std::cout << "null";
    adlx_double temperature=0, power=0;
    std::cout << ",\"temperature_c\":";
    if (ADLX_SUCCEEDED(result) && temp_supported && ADLX_SUCCEEDED(metrics->GPUTemperature(&temperature)))
      std::cout << temperature;
    else std::cout << "null";
    std::cout << ",\"power_w\":";
    if (ADLX_SUCCEEDED(result) && power_supported && ADLX_SUCCEEDED(metrics->GPUPower(&power)))
      std::cout << power;
    else std::cout << "null";
    std::cout << "}" << std::endl;
    if (sample+1<count) std::this_thread::sleep_for(std::chrono::seconds(1));
  }
  return 0;
}
