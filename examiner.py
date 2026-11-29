"""Examiner Varga, examining officer of the Sovereign Trade Assembly, who runs the Trade Dog check flight.

Pure module: no SDL, no game import. Formal, dry, one short sentence a line, praise only when earned, never a joke. Herbert
mutters his asides in the pilot's ear during her test; she never hears him. Placeholders: {skill} is the skill the
pilot has yet to show, {minutes} the wait before a retake. Every line fits Herbert's flight card, so each fits the panel too.
"""
import random

FACES = ('neutral', 'noting', 'sceptical', 'approving', 'stern')

LINES = {
    'booked': (
        "Booked: launch within two minutes, Skipper.",
        "You have two minutes to launch, Skipper.",
    ),
    'brief_launch': (
        "Part one: launch, and call station control on the radio.",
    ),
    'brief_beacon': (
        "Part two: fly to the marker beacon, jump drive cold.",
    ),
    'brief_distress': (
        "Part three: answer the DSC distress call and reach the ship in time.",
    ),
    'brief_dock': (
        "Part four: dock within five minutes, speed 20 or under, square in the slot.",
    ),
    'part_good': (
        "Acceptable.",
        "Correct, proceed.",
    ),
    'part_poor': (
        "Below standard, noted.",
        "Not to standard, continue.",
    ),
    'pass': (
        "You have passed, Skipper.",
        "Passed, which is no reason to relax.",
    ),
    'fail': (
        "Not passed: not every part was to standard.",
        "Not today, Skipper: below standard, so book again.",
    ),
    'aborted': (
        "Check flight ended: book another.",
    ),
    'not_ready': (
        "Not ready, Skipper: {skill} is not yet shown.",
        "{skill} first, Skipper.",
    ),
    'online_only': (
        "I examine online pilots only, Skipper: connect to a server.",
    ),
    'wait': (
        "You may sit again in {minutes} minutes.",
        "Rules are rules: {minutes} minutes, Skipper.",
    ),
}

_FACE_OF = {}
for _face, _keys in (
        ('neutral', 'booked brief_launch brief_beacon brief_distress brief_dock'),
        ('noting', 'part_good'),
        ('sceptical', 'part_poor not_ready online_only'),
        ('approving', 'pass'),
        ('stern', 'fail aborted wait')):
    for _key in _keys.split(): _FACE_OF[_key] = _face


def face_for(key):
    """Which of her faces she wears saying this line; neutral for anything unlisted."""
    return _FACE_OF.get(key, 'neutral')


def line(key, rng=random, **fmt):
    """One of the key's lines at random, its placeholders filled."""
    return rng.choice(LINES[key]).format(**fmt)


# What Herbert mutters on his card during her test: she cannot hear him.
HERBERT_ASIDES = (
    "She can't hear me, rookie, so throttle back.",
    "Easy, she's watching the speed.",
    "Breathe, rookie, you've done harder.",
    "Dead centre in the slot, mind.",
    "Nobody ever failed for being slow.",
    "Eyes on the beacon, not on her.",
)
