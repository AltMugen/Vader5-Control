"""Offline codec tests for extended LTCF charge and LTRX trigger kinds."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dynamic_lighting as codec


class ExtendedCodecTests(unittest.TestCase):
    def test_ltcf_mode4_and_layout2_roundtrip_same_size(self):
        base = codec.default_config()
        charge = replace(base.charge, mode=4, layout=2, direction=-1)
        config = replace(base, charge=charge).validate()
        encoded = config.encode()
        self.assertEqual(len(encoded), 137)
        self.assertEqual(codec.decode(encoded), config)
        # Mode 4 is constant and does not need event duration.
        self.assertEqual(replace(config, charge=replace(
            charge, event_duration_ms=0, layout=2)).encode()[0:4], b'LTCF')
        for bad in (
                replace(base, charge=replace(base.charge, mode=5)),
                replace(base, charge=replace(base.charge, layout=3))):
            with self.assertRaises(codec.LightingCodecError):
                bad.encode()

    def test_ltcf_v1_rejects_extended_mode_and_layout(self):
        import binascii
        import struct
        base = codec.default_config()
        payload_v2 = base.encode()[codec.LTCF_HEADER:codec.LTCF_HEADER + codec.LTCF_V1_PAYLOAD]
        header = b'LTCF' + bytes((1,)) + struct.pack('<H', codec.LTCF_V1_PAYLOAD)
        for offset, value in ((62, 4), (63, 2)):
            payload = bytearray(payload_v2)
            payload[offset] = value
            blob = (header + struct.pack('<H', binascii.crc_hqx(bytes(payload), 0xffff)) +
                    bytes(payload))
            with self.assertRaises(codec.LightingCodecError):
                codec.decode(blob)

    def test_ltrx_analog_kinds_mask_and_ignored_duration(self):
        for kind in (codec.REACTION_ANALOG_SCALE, codec.REACTION_ANALOG_FILL):
            for mask in (1 << 12, 1 << 13, (1 << 12) | (1 << 13)):
                slot = codec.ReactionSlot(kind, mask, (1, 2, 3), 100, 0)
                cfg = codec.LightingReactionsConfig(
                    slots=(slot,) + (codec.ReactionSlot(),) * 7).validate()
                encoded = cfg.encode()
                self.assertEqual(len(encoded), 97)
                self.assertEqual(codec.LightingReactionsConfig.decode(encoded), cfg)
            for mask in ((1 << 4), (1 << 12) | (1 << 4), 0):
                with self.assertRaises(codec.LightingCodecError):
                    codec.LightingReactionsConfig(slots=(
                        codec.ReactionSlot(kind, mask, (1, 2, 3), 100, 0),
                    ) + (codec.ReactionSlot(),) * 7).validate()

    def test_ltrx_battery_overlay_any_mask_and_nonzero_duration(self):
        for mask in (1 << 25, 1 << 4, (1 << 12) | (1 << 13) | (1 << 31)):
            slot = codec.ReactionSlot(
                codec.REACTION_BATTERY_OVERLAY, mask, (0, 0, 0), 100, 2000)
            cfg = codec.LightingReactionsConfig(
                slots=(slot,) + (codec.ReactionSlot(),) * 7).validate()
            self.assertEqual(len(cfg.encode()), 97)
            self.assertEqual(codec.LightingReactionsConfig.decode(cfg.encode()), cfg)
        with self.assertRaises(codec.LightingCodecError):
            codec.LightingReactionsConfig(slots=(
                codec.ReactionSlot(codec.REACTION_BATTERY_OVERLAY, 1 << 25,
                                   (0, 0, 0), 100, 0),
            ) + (codec.ReactionSlot(),) * 7).validate()


if __name__ == '__main__':
    unittest.main()
