# Why every patch in this repo asserts

**Two silent no-op patches in a row cost bench sessions 52 and 53.**

Python's `str.replace()` returns the string **unchanged** when the target is absent. No error,
no warning, exit code 0. A patch script that ends with "patched" has proved nothing.

- **Session 52 → 53.** The banner declaring `SCK_EDGE_SKIP` was patched from the wrong working
  directory. The script failed, the commit and the hand-back both described the line as
  present, and the bench was told to read a line that did not exist.
- **Session 53 → 54.** The SCK edge-skip loop was "added" by a `.replace()` whose anchor did
  not match. **The block was never in the file.** Three skip values produced byte-for-byte
  identical captures, stage 5 never fired, and the bench correctly reasoned that the loop must
  be bypassed entirely — which it was, by absence.

**The rule:** every edit asserts its anchor before writing and asserts its result after, and
where the change is behavioural the *instrument* reports it at runtime too. The edge-skip now
writes stage 6 on entry and stage 7 on exit, so its presence is measured rather than assumed.

**The bench proved the second one only because a control arm was ordered.** `SKIP_NONE`
reproduced `SKIP_SMALL` byte for byte. Two arms would have shown "200 and 32 look alike" and
invited a story about both landing in an idle stretch. The control is what turned a plausible
story into a proof.
