"""Temporal influence percentages of the easing presets."""

# Incoming, outgoing. Both endpoint speeds are zero.
INFLUENCE = {
    'kb_in': (100, 16.66667),
    'kb_in_quick': (100, 0.1),
    'kb_out': (16.66667, 100),
    'kb_out_quick': (0.1, 100),
    'kb_in_out': (100, 50),
    'kb_out_in': (50, 100),
}
LABELS = {
    'kb_in': 'Ease In',
    'kb_in_quick': 'Ease In Quick',
    'kb_out': 'Ease Out',
    'kb_out_quick': 'Ease Out Quick',
    'kb_in_out': 'Ease In-Out',
    'kb_out_in': 'Ease Out-In',
    'kb_linear': 'Linear',
    'kb_hold': 'Hold',
}
