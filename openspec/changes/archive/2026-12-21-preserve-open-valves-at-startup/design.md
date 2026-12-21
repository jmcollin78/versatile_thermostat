## Context

During initialization an open valve can report its position before the thermostat has calculated demand. A zero in the public opening attribute can represent either pending demand or a decision to close.

## Decisions

Keep pending demand distinct internally. Compare the first calculated target directly with the reported position, which already uses the valve's scale. Applying the opening curve to that position could suppress a genuine close.

## Verification

Record the sequence of valve writes through the first control cycle. Checking only the final position would miss a brief closure.
