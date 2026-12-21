import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vader5_factory_updater import constants, planner, protocol


def info(main=0x7154, si=0x3605, rf=0x1048, dongle=0x0485,
         gpa6=False, connection=None, features=None, model=130):
    cls = protocol.DeviceInfo
    connection = connection if connection is not None else (1 if gpa6 else 1)
    features = features if features is not None else (0x27 if gpa6 else 0)
    return cls(model, connection, main, dongle, si, 0, 0, 0, rf,
               5, False, features, gpa6)


class PlannerTests(unittest.TestCase):
    def names(self, phases):
        return [p['name'] for p in phases]

    def test_legacy_si_versions_and_order(self):
        for si in (0x3517, 0x3518):
            plan = planner.plan_controller(info(si=si, rf=0x1024))
            self.assertEqual(self.names(plan), ['si', 'rf', 'main'])
            self.assertEqual([(p['chip_module'], p['chip_type']) for p in plan],
                             [(2, 9), (1, 2), (0, 5)])
        self.assertEqual(self.names(planner.plan_controller(
            info(main=0x7154, si=0x3605, rf=0x1024))), ['rf', 'main'])
        self.assertEqual(self.names(planner.plan_controller(
            info(main=0x7154, si=0x3517, rf=0x1048))), ['si', 'main'])
        self.assertEqual(self.names(planner.plan_controller(
            info(main=0x7154, si=0x3605, rf=0x1048))), ['main'])

    def test_target_state_complete(self):
        target = info(main=0x7228, si=0x3605, rf=0x1048, gpa6=True, connection=0)
        self.assertEqual(planner.plan_controller(target), [])

    def test_main_first_and_old_si_with_new_main_refused(self):
        with self.assertRaisesRegex(planner.PlanError, 'SI'):
            planner.plan_controller(info(main=0x7228, si=0x3517, rf=0x1048,
                                         gpa6=True, connection=0))
        with self.assertRaisesRegex(planner.PlanError, 'RF'):
            planner.plan_controller(info(main=0x7228, si=0x3605, rf=0x1024,
                                         gpa6=True, connection=0))
        with self.assertRaisesRegex(planner.PlanError, 'unsupported Main'):
            planner.plan_controller(info(main=0x7000, gpa6=True, connection=0))
        with self.assertRaisesRegex(planner.PlanError, 'wired'):
            planner.plan_controller(info(main=0x7154, si=0x3517, rf=0x1024,
                                         connection=2))
        with self.assertRaisesRegex(planner.PlanError, 'unsupported SI'):
            planner.plan_controller(info(si=0x3500, rf=0x1024))
        with self.assertRaisesRegex(planner.PlanError, 'newer'):
            planner.plan_controller(info(si=0x3517, rf=0x1060))
        with self.assertRaisesRegex(planner.PlanError, 'DeviceType'):
            planner.plan_controller(info(model=128))

    def test_receiver_is_separate_with_checks(self):
        old = info(main=0x7154, connection=2, dongle=0x0467)
        plan = planner.plan_receiver(old)
        self.assertEqual(len(plan), 1)
        self.assertEqual((plan[0]['name'], plan[0]['chip_module'], plan[0]['chip_type']),
                         ('receiver', 6, 2))
        self.assertEqual(planner.plan_receiver(
            info(main=0x7154, connection=2, dongle=0x0485)), [])
        new = info(main=0x7228, connection=1, dongle=0x0483, gpa6=True)
        self.assertEqual(planner.plan_receiver(new)[0]['name'], 'receiver')
        with self.assertRaisesRegex(planner.PlanError, 'dongle'):
            planner.plan_receiver(info(main=0x7154, connection=1, dongle=0x0467))
        with self.assertRaisesRegex(planner.PlanError, 'unavailable'):
            planner.plan_receiver(info(main=0x7154, connection=2, dongle=0))
        with self.assertRaisesRegex(planner.PlanError, 'newer'):
            planner.plan_receiver(info(main=0x7154, connection=2, dongle=0x0500))

    def test_post_phase_verification(self):
        legacy = info(main=0x7154, si=0x3605, rf=0x1048, connection=1)
        planner.verify_after_controller_phase([], 'si', legacy)
        planner.verify_after_controller_phase([], 'rf', legacy)
        target = info(main=0x7228, si=0x3605, rf=0x1048, gpa6=True, connection=0)
        planner.verify_after_controller_phase([], 'main', target)
        with self.assertRaisesRegex(planner.PlanError, 'SI'):
            planner.verify_after_controller_phase([], 'main',
                info(main=0x7228, si=0x3517, rf=0x1048, gpa6=True, connection=0))
        with self.assertRaisesRegex(planner.PlanError, 'feature'):
            planner.verify_after_controller_phase([], 'main',
                info(main=0x7228, si=0x3605, rf=0x1048, features=0x0f,
                     gpa6=True, connection=0))
        planner.verify_after_receiver(info(connection=2, dongle=0x0485))
        with self.assertRaisesRegex(planner.PlanError, 'receiver'):
            planner.verify_after_receiver(info(connection=2, dongle=0x0483))


class ProtocolTests(unittest.TestCase):
    def frame(self, payload, command=1):
        body = bytearray(32)
        body[0:5] = bytes((0x5a, 0xa5, command, 1, 0))
        body[5:5 + len(payload)] = payload
        body[31] = sum(body[2:31]) & 255
        return bytes(body)

    def payload(self, main=0x7154, connection=1, battery_byte=0x15,
                si=0x3605, dongle=0x0467, rf=0x1024, features=0x27):
        p = bytearray(25)
        p[0] = 130
        p[1] = connection
        p[6] = battery_byte
        vals = (main, dongle, si, 0, 0, 0, rf)
        for i, value in enumerate(vals):
            p[10 + 2 * i:12 + 2 * i] = value.to_bytes(2, 'big')
        p[24] = features
        return bytes(p)

    def test_legacy_and_gpa6_framing(self):
        self.assertEqual(protocol.switch_request(2),
                         bytes.fromhex('005aa51f030224') + bytes(25))
        self.assertEqual(protocol.switch_request(0)[5], 0)
        self.assertEqual(len(protocol.gpa6_frame(1)), 32)
        self.assertEqual(protocol.gpa6_frame(1)[31],
                         sum(protocol.gpa6_frame(1)[2:31]) & 255)
        with self.assertRaises(ValueError):
            protocol.switch_request(3)
        with self.assertRaises(ValueError):
            protocol.gpa6_frame(1, bytes(28))

    def test_info_parses_legacy_and_gpa6_formats(self):
        legacy = protocol.parse_info_reply(self.frame(self.payload()))
        self.assertEqual((legacy.model, legacy.cable, legacy.receiver), (130, True, False))
        self.assertEqual((legacy.main, legacy.si, legacy.rf, legacy.dongle),
                         (0x7154, 0x3605, 0x1024, 0x0467))
        self.assertEqual((legacy.battery, legacy.charging, legacy.gpa6),
                         (5, True, False))
        new = protocol.parse_info_reply(self.frame(self.payload(
            main=0x7228, connection=1, battery_byte=0x25, rf=0x1048,
            dongle=0x0485)))
        self.assertTrue(new.gpa6)
        self.assertEqual((new.receiver, new.cable), (True, False))
        self.assertEqual((new.battery, new.charging), (5, True))
        with self.assertRaises(protocol.ProtocolError):
            protocol.parse_info_reply(self.frame(self.payload(main=0x7228, connection=2)))
        with self.assertRaises(protocol.ProtocolError):
            protocol.parse_info_reply(self.frame(self.payload(main=0x7228,
                                                               connection=1))[:-1] + b'\x00')

    def test_legacy_heartbeat_without_checksum_is_only_command1_old(self):
        raw = bytearray(self.frame(self.payload()))
        raw[31] ^= 1
        parsed = protocol.parse_info_reply(bytes(raw))
        self.assertEqual(parsed.main, 0x7154)
        raw_new = bytearray(self.frame(self.payload(main=0x7228, connection=1,
                                                    rf=0x1048)))
        raw_new[31] ^= 1
        with self.assertRaisesRegex(protocol.ProtocolError, 'checksum'):
            protocol.parse_info_reply(bytes(raw_new))
        damaged = bytearray(self.frame(self.payload()))
        damaged[2] = 0x10
        with self.assertRaisesRegex(protocol.ProtocolError, 'command-1'):
            protocol.parse_info_reply(bytes(damaged))


if __name__ == '__main__':
    unittest.main()
