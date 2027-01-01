# Design

## Decision

Keep admission in the window manager and consult it at the direct climate
service entry points before updating requested state or notifying plugins. The
existing plugin hook observes accepted commands. The window manager already
has the processed detection state, action and bypass status.

The request is a start only when the requested mode is off and the incoming
mode is active. This keeps normal restoration of active demand and permits an
explicit off to cancel it. A combined mode and temperature request is treated
as one command. Temperature-only commands retain their usual handling.
