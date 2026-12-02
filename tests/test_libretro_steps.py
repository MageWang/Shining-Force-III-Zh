"""Validate interactive inputs without loading a native core or game."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from libretro_probe import step_command


class StepInputTests(unittest.TestCase):
    def test_bounded_actions_and_clean_quit(self):
        self.assertEqual(step_command({'frames':6,'buttons':['up','b'],'state':True}),(6,['up','b'],True))
        self.assertEqual(step_command({}),(1,[],False))
        self.assertIsNone(step_command({'quit':True}))

    def test_invalid_commands_do_not_reach_native_core(self):
        for value in ([],{'frames':0},{'frames':10001},{'frames':True},
                      {'buttons':['unknown']},{'buttons':'b'},{'state':'yes'},
                      {'quit':True,'frames':1},{'file':'elsewhere'}):
            with self.subTest(value=value),self.assertRaises(ValueError):
                step_command(value)


if __name__=='__main__':
    unittest.main()
