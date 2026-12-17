import unittest,random
from engine import Engine
from protocol import pack,unpack
class Rules(unittest.TestCase):
 def test_bounce_and_three_point_win(self):
  e=Engine(random.Random(2));e.countdown=0;e.x=.07;e.y=.5;e.vx=-.5;e.vy=0;e.swing(0);e.step(.04)
  self.assertGreater(e.vx,0)
  for i in range(3):
   e.countdown=0;e.x=1.025;e.y=.1;e.vx=.6;e.vy=0;e.step(.04)
  self.assertEqual(e.score,[3,0]);self.assertEqual(e.winner,0)
  e.step(.04);self.assertEqual(e.score,[3,0])
 def test_missing_or_early_swing_does_not_return_ball(self):
  for early in (False,True):
   e=Engine();e.countdown=0
   if early:
    self.assertTrue(e.swing(0))
    for _ in range(12):e.step(.04)
   e.x=.07;e.y=.5;e.vx=-.5;e.vy=0;e.step(.04)
   self.assertLess(e.vx,0)
 def test_swing_cooldown_and_contact(self):
  e=Engine();e.countdown=0
  self.assertTrue(e.swing(0));self.assertFalse(e.swing(0))
  e.x=.07;e.y=.5;e.vx=-.5;e.vy=0;e.step(.04)
  self.assertGreater(e.vx,0);self.assertEqual(e.hits,[1,0])
  for _ in range(13):e.step(.04)
  self.assertTrue(e.swing(0))
 def test_wall_and_mouse_limits(self):
  e=Engine();e.countdown=0;e.y=.013;e.vy=-.5;e.step(.04);self.assertGreater(e.vy,0)
  e.move(0,-100);self.assertEqual(e.p[0],.095)
  e.move(1,100);self.assertEqual(e.p[1],.905)
 def test_signed_packets(self):
  raw=pack({'gid':'a','kind':'input','seq':1,'y':.4},'test-key');self.assertEqual(unpack(raw,'test-key')['body']['y'],.4)
  with self.assertRaises(ValueError):unpack(raw,'wrong-key')
if __name__=='__main__':unittest.main()
