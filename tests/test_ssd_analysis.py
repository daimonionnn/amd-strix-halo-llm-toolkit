import unittest

from windows.analyze_ssd_crossover import telemetry_summary, weighted


class SSDAnalysisTests(unittest.TestCase):
    def sample(self, timestamp, read_iops, latency):
        return {"timestamp": timestamp, "disks": {"0 C: F:": {
            "read_bytes_s": read_iops * 4096, "write_bytes_s": 0,
            "read_iops": read_iops, "write_iops": 0,
            "read_latency_s": latency, "write_latency_s": 0,
            "queue": 0, "avg_queue": 0.01, "idle_percent": 99}},
            "adlx": {}, "paging": {"page_read_iops": 0, "pages_input_s": 0},
            "host": {"memory_available": 24 * 2**30}, "top_process_io": []}

    def test_counter_intervals_are_clipped_and_latency_is_io_weighted(self):
        samples = [self.sample(0, 0, 0), self.sample(1, 10, .002), self.sample(2, 20, .004)]
        result = telemetry_summary(samples, [(.5, 1.5)])
        disk = result["disks"]["Samsung-C"]
        self.assertEqual(result["duration_seconds"], 1)
        self.assertEqual(disk["read_operations_approx"], 15)
        self.assertAlmostEqual(disk["physical_read_mib"], 15 * 4096 / 2**20)
        self.assertAlmostEqual(disk["read_latency_ms_io_weighted"], 10 / 3)
        self.assertIsNone(result["gpu_clock_mhz_mean"])
        self.assertIsNone(result["disks"]["Kingston-D"]["physical_read_mib"])

    def test_no_reads_have_unavailable_latency_and_missing_values_are_not_zero(self):
        samples = [self.sample(0, 0, 0), self.sample(1, 0, 0)]
        result = telemetry_summary(samples, [(0, 1)])
        self.assertIsNone(result["disks"]["Samsung-C"]["read_latency_ms_io_weighted"])
        self.assertIsNone(weighted([(None, 1)]))
        self.assertEqual(weighted([(None, 1), (10, 2), (40, 1)]), 20)


if __name__ == "__main__":
    unittest.main()
