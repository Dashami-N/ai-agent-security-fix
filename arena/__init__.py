"""Red Team Arena: run an attack against the real assistant and the original v0.3.

Both sides use real code from this repository:
  assistant/     the fixed assistant (what is on main)
  arena/v03/     an untouched copy of the first commit, before any fix

The Arena only reads and runs them. It changes nothing in assistant/.
"""
