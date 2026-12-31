import unittest
from unittest import mock

import ruv


class CoreMaskTests(unittest.TestCase):
    def test_core_ids_map_into_expected_bits(self):
        self.assertEqual(ruv._core_mask(0), 0)
        self.assertEqual(ruv._core_mask(7), 7 << 20)
        self.assertEqual(ruv._core_mask(8), 256 << 20)
        self.assertEqual(ruv._core_mask(15), (256 | 7) << 20)

    def test_out_of_range_core_is_rejected(self):
        with self.assertRaises(ValueError):
            ruv._core_mask(-1)
        with self.assertRaises(ValueError):
            ruv._core_mask(16)


class SignedConversionTests(unittest.TestCase):
    def test_negative_offsets(self):
        self.assertEqual(ruv._to_signed_32(0xFFFFFFE2), -30)

    def test_min_int32_is_negative(self):
        self.assertEqual(ruv._to_signed_32(0x80000000), -(2**31))

    def test_max_int32_is_positive(self):
        self.assertEqual(ruv._to_signed_32(0x7FFFFFFF), 2**31 - 1)


class SmuCommandTests(unittest.TestCase):
    def _run(self, status, response=(0, 0, 0, 0, 0, 0)):
        with mock.patch.object(ruv, "_write192", return_value=True) as w192, \
             mock.patch.object(ruv, "_write32", return_value=True) as w32, \
             mock.patch.object(ruv, "_read32", return_value=status), \
             mock.patch.object(ruv, "_read192", return_value=response):
            result = ruv._smu_command(0x48, 0x1234)
        return result, w192, w32

    def test_success_returns_response_args(self):
        response = (0xFFFFFFE2, 0, 0, 0, 0, 0)
        result, w192, w32 = self._run(0x01, response)
        self.assertEqual(result, response)
        w192.assert_called_once_with(ruv.SMU_ARGS, 0x1234, 0, 0, 0, 0, 0)
        w32.assert_called_once_with(ruv.MP1_CMD, 0x48)

    def test_error_status_raises_named_error(self):
        with self.assertRaises(ruv.SmuError) as ctx:
            self._run(0xFF)
        self.assertEqual(ctx.exception.status, 0xFF)
        self.assertEqual(ctx.exception.op, 0x48)
        self.assertIn("FAILED", str(ctx.exception))

    def test_waiting_status_times_out(self):
        with mock.patch.object(ruv, "POLL_TIMEOUT_S", 0.0), \
             mock.patch.object(ruv, "POLL_INTERVAL_S", 0.0):
            with self.assertRaises(ruv.SmuTimeoutError):
                self._run(0x00)

    def test_failed_write_raises(self):
        with mock.patch.object(ruv, "_write192", return_value=False):
            with self.assertRaises(IOError):
                ruv._smu_command(0x48, 0)


class OffsetTests(unittest.TestCase):
    def test_get_core_offset_sign_extends_readback(self):
        with mock.patch.object(ruv, "_smu_command", return_value=(0xFFFFFFE2, 0, 0, 0, 0, 0)) as cmd:
            self.assertEqual(ruv.get_core_offset(3), -30)
        cmd.assert_called_once_with(ruv.OP_GET_CORE_OFFSET, ruv._core_mask(3))

    def test_set_core_offset_encodes_mask_and_value(self):
        with mock.patch.object(ruv, "_smu_command", return_value=(0,) * 6) as cmd:
            ruv.set_core_offset(8, -30)
        cmd.assert_called_once_with(ruv.OP_SET_CORE_OFFSET, ruv._core_mask(8) | (-30 & 0xFFFF))

    def test_set_rejects_out_of_range_offset(self):
        with self.assertRaises(ValueError):
            ruv.set_core_offset(0, -500)

    def test_apply_offset_reports_per_core_results(self):
        with mock.patch.object(ruv, "set_core_offset", side_effect=[None, RuntimeError("boom"), None]), \
             mock.patch.object(ruv, "discover_core_ids", return_value=[0, 1, 2]), \
             mock.patch.object(ruv, "get_core_offset", side_effect=[-30, -25]), \
             mock.patch.object(ruv.time, "sleep"):
            results = ruv.apply_offset(-30, 3)
        self.assertEqual([r["ok"] for r in results], [True, False, False])
        self.assertEqual(results[0]["actual"], -30)
        self.assertIn("boom", results[1]["error"])
        self.assertEqual(results[2]["actual"], -25)
        self.assertIsNone(results[2]["error"])

    def test_apply_offset_uses_real_slots(self):
        with mock.patch.object(ruv, "discover_core_ids", return_value=[0, 2, 9]) as discover, \
             mock.patch.object(ruv, "set_core_offset") as set_offset, \
             mock.patch.object(ruv, "get_core_offset", return_value=-20), \
             mock.patch.object(ruv.time, "sleep"):
            results = ruv.apply_offset(-20, 2, 3)
        discover.assert_called_once_with(3)
        self.assertEqual([c.args for c in set_offset.call_args_list], [(0, -20), (2, -20)])
        self.assertEqual([r["core"] for r in results], [0, 1])

    def test_apply_offset_rejects_invalid_core_count(self):
        with self.assertRaises(ValueError):
            ruv.apply_offset(-30, 0)
        with self.assertRaises(ValueError):
            ruv.apply_offset(-30, 17)



class DiscoverCoreIdsTests(unittest.TestCase):
    def _discover(self, cores, present, status=0xFF):
        def read(core_id):
            if core_id not in present:
                raise ruv.SmuError(ruv.OP_GET_CORE_OFFSET, status)
            return 0

        with mock.patch.object(ruv, "get_core_offset", side_effect=read):
            return ruv.discover_core_ids(cores)

    def test_full_die_is_sequential(self):
        self.assertEqual(self._discover(8, set(range(8))), list(range(8)))

    def test_disabled_slots_are_skipped(self):
        slots = [0, 1, 3, 4, 6, 7, 8, 9, 10, 12, 13, 15]
        self.assertEqual(self._discover(12, set(slots)), slots)

    def test_falls_back_when_cores_are_missing(self):
        self.assertEqual(self._discover(6, {0, 1}), list(range(6)))

    def test_busy_smu_is_not_treated_as_a_disabled_core(self):
        self.assertEqual(self._discover(6, {1, 2, 3, 4, 5, 6}, ruv.STATUS_BUSY), list(range(6)))

    def test_invalid_count_is_rejected(self):
        with self.assertRaises(ValueError):
            ruv.discover_core_ids(17)


if __name__ == "__main__":
    unittest.main()
