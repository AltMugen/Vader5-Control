"""Simulated SDL3 enumeration and input, no physical controllers."""
import ctypes as C
import unittest
from unittest.mock import patch
from vader5qt import compat

backend=compat.backend


class FakeSDL:
    def __init__(self,rows,fail=()):
        # id -> (name,path,vendor,product)
        self.rows=rows;self.fail=set(fail);self.opened=[];self.freed=False
        self.raw_calls=[];self.semantic_calls=[];self.sensor_calls=[];self.closed=[]
        self.ids=(C.c_uint32*len(rows))(*rows.keys())
    def SDL_PumpEvents(self):pass
    def SDL_GetGamepads(self,count):count._obj.value=len(self.rows);return self.ids
    def SDL_free(self,ids):self.freed=True
    def SDL_GetGamepadNameForID(self,id):return self.rows[id][0].encode()
    def SDL_GetGamepadPathForID(self,id):return self.rows[id][1].encode()
    def SDL_GetGamepadVendorForID(self,id):return self.rows[id][2]
    def SDL_GetGamepadProductForID(self,id):return self.rows[id][3]
    def SDL_OpenGamepad(self,id):self.opened.append(id);return None if id in self.fail else id
    def SDL_GetGamepadJoystick(self,pad):self.raw_calls.append('joystick');return pad
    def SDL_GamepadHasSensor(self,pad,sensor):self.sensor_calls.append(sensor);return True
    def SDL_SetGamepadSensorEnabled(self,*_):return True
    def SDL_GetGamepadSensorData(self,pad,sensor,values,count):values[:]=(1.,2.,3.);return True
    def SDL_GamepadConnected(self,pad):return True
    def SDL_GetGamepadButton(self,pad,index):self.semantic_calls.append(index);return index in (0,11,14,16,19)
    def SDL_GetNumJoystickButtons(self,joy):self.raw_calls.append('count');return 21
    def SDL_GetJoystickButton(self,joy,index):self.raw_calls.append(index);return index in (0,11,15)
    def SDL_GetJoystickHat(self,joy,index):self.raw_calls.append('hat');return 2
    def SDL_GetGamepadAxis(self,pad,index):return (0,100,-100,0,18000,0)[index]
    def SDL_GetGamepadPowerInfo(self,pad,percent):return 0
    def SDL_GetGamepadFirmwareVersion(self,pad):return 0
    def SDL_CloseGamepad(self,pad):self.closed.append(pad)
    def SDL_QuitSubSystem(self,which):pass


F5_XINPUT=('XInput Controller #1','XInput#0',0x37d7,0x2401)
F5_NATIVE=('Flydigi Vader 5 Pro','HID#Vader5',0x37d7,0x2401)
XBOX=('XInput Controller #2','XInput#1',0x045e,0x028e)


class InputReaderTests(unittest.TestCase):
    def make(self,rows,fail=()):
        r=backend.InputReader();r.sdl=FakeSDL(rows,fail);r.virtual=False;r.waiting=True
        return r

    def test_exact_windows_generic_xinput_semantic_controls_only(self):
        r=self.make({1:XBOX,2:F5_XINPUT})
        with patch.object(backend,'WINDOWS',True):
            self.assertTrue(r._open_available());self.assertEqual(r.sdl.opened,[2]);self.assertTrue(r.sdl.freed)
            self.assertTrue(r.semantic_xinput)
            sample=r.poll()
            self.assertEqual(sample['pressed'],{'a','up','right','lt'})
            self.assertEqual(r.sdl.semantic_calls,list(range(15)))
            self.assertEqual(r.sdl.raw_calls,[]);self.assertEqual(r.sdl.sensor_calls,[])
            self.assertEqual(sample['motion'],{});self.assertEqual(len(sample['axes']),6)
            self.assertEqual(sample['firmware'],'');self.assertIsNone(sample['battery'])
            r.close();self.assertFalse(r.semantic_xinput);self.assertEqual(r.sdl.closed,[2])

    def test_other_ids_path_and_non_windows_are_rejected(self):
        rows={1:XBOX,2:('XInput Controller #3','XInput#3',0x37d7,0x1234),3:('XInput Controller #4','XInput#4',0x1234,0x2401),
              4:('XInput Controller #5','SomeHID#5',0x37d7,0x2401),5:('XInput Controller #6','XInput#0/other',0x37d7,0x2401)}
        with patch.object(backend,'WINDOWS',True):
            r=self.make(rows);self.assertFalse(r._open_available());self.assertFalse(r.sdl.opened)
        with patch.object(backend,'WINDOWS',False):
            r=self.make({1:F5_XINPUT});self.assertFalse(r._open_available());self.assertFalse(r.sdl.opened)
        with patch.object(backend,'WINDOWS',True):
            r=self.make({1:F5_XINPUT});r.bluetooth_address='XInput#0'.casefold();self.assertFalse(r._open_available())

    def test_native_first_even_when_generic_enumerates_first(self):
        with patch.object(backend,'WINDOWS',True):
            r=self.make({1:F5_XINPUT,2:F5_NATIVE})
            self.assertTrue(r._open_available());self.assertEqual(r.sdl.opened,[2]);self.assertFalse(r.semantic_xinput)
            self.assertEqual(r.poll()['pressed'],{'a','m1','c','right','lt'})
            self.assertEqual(r.sdl.semantic_calls,[]);self.assertEqual(r.sdl.sensor_calls,[1,2])
            self.assertEqual(set(r.poll()['motion']),{'accel','gyro'})
            failed=self.make({1:F5_XINPUT,2:F5_NATIVE},fail=(2,))
            self.assertTrue(failed._open_available());self.assertEqual(failed.sdl.opened,[2,1]);self.assertTrue(failed.semantic_xinput)

    def test_linux_native_preserves_raw_buttons_hat_and_sensors(self):
        with patch.object(backend,'WINDOWS',False):
            r=self.make({1:F5_NATIVE});self.assertTrue(r._open_available())
            sample=r.poll()
            self.assertEqual(sample['pressed'],{'a','m1','c','right','lt'})
            self.assertEqual(r.sdl.semantic_calls,[]);self.assertEqual(sample['motion']['gyro'],(1.,2.,3.))

    def test_named_device_on_xinput_path_still_uses_semantics(self):
        with patch.object(backend,'WINDOWS',True):
            r=self.make({1:('Vader5 Pro','XInput#0',0x37d7,0x2401)})
            self.assertTrue(r._open_available());self.assertTrue(r.semantic_xinput)
            self.assertEqual(r.poll()['pressed'],{'a','up','right','lt'})
