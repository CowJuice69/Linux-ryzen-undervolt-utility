import tempfile
import unittest
from pathlib import Path

from cpu import detect_cpu


def make_cpuinfo(
    vendor="AuthenticAMD",
    family=25,
    model=33,
    sockets=1,
    cores_per_socket=8,
    threads_per_core=2,
    include_topology=True,
    include_cpu_cores=True,
):
    blocks = []
    cpu = 0
    for socket in range(sockets):
        for core in range(cores_per_socket):
            for _ in range(threads_per_core):
                lines = [
                    f"processor\t: {cpu}",
                    f"vendor_id\t: {vendor}",
                    f"cpu family\t: {family}",
                    f"model\t\t: {model}",
                    "model name\t: AMD Ryzen",
                ]
                if include_topology:
                    lines.append(f"physical id\t: {socket}")
                    lines.append(f"core id\t\t: {core}")
                if include_cpu_cores:
                    lines.append(f"cpu cores\t: {cores_per_socket}")
                blocks.append("\n".join(lines))
                cpu += 1
    return "\n\n".join(blocks) + "\n\n"


class DetectCpuTests(unittest.TestCase):
    def detect(self, text, **kwargs):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cpuinfo"
            path.write_text(text, encoding="utf-8")
            return detect_cpu(path, **kwargs)

    def test_vermeer_5700x3d(self):
        info = self.detect(make_cpuinfo(family=25, model=33))
        self.assertEqual(info.codename, "Vermeer")
        self.assertEqual(info.support, "supported")
        self.assertEqual(info.cores, 8)

    def test_cezanne_is_untested(self):
        info = self.detect(make_cpuinfo(family=25, model=80))
        self.assertEqual((info.codename, info.support), ("Cezanne", "untested"))

    def test_matisse_is_unsupported(self):
        info = self.detect(make_cpuinfo(family=23, model=113))
        self.assertEqual((info.codename, info.support), ("Matisse", "unsupported"))

    def test_dual_socket_counts_physical_cores(self):
        info = self.detect(make_cpuinfo(sockets=2, cores_per_socket=8))
        self.assertEqual(info.cores, 16)

    def test_fallback_to_cpu_cores_field_without_topology(self):
        info = self.detect(make_cpuinfo(include_topology=False, sockets=2, cores_per_socket=6, threads_per_core=1))
        self.assertEqual(info.cores, 6)

    def test_fallback_to_cpu_count_without_any_info(self):
        info = self.detect(make_cpuinfo(include_topology=False, include_cpu_cores=False), fallback_count=4)
        self.assertEqual(info.cores, 4)

    def test_intel_is_unsupported(self):
        info = self.detect(make_cpuinfo(vendor="GenuineIntel", family=6, model=158))
        self.assertEqual(info.support, "unsupported")

    def test_missing_cpuinfo(self):
        info = detect_cpu(Path("/nonexistent/cpuinfo"), fallback_count=2)
        self.assertEqual(info.cores, 2)
        self.assertEqual(info.support, "unsupported")


if __name__ == "__main__":
    unittest.main()
