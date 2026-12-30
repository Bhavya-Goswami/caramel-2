"""Generate 'Milo and the Night Train' line-by-line with CaramelEngine (loaded once)."""
from pathlib import Path
from caramel import CaramelEngine

FEMALE = "caramel-2-female"
MALE = "caramel-2-male"

# (filename, voice, tone, text) — 1-3 sentences per line, numbers written out
LINES = [
    ("story_01.wav", FEMALE, "normal",
     "Once upon a time... <p:500> well, just last Tuesday, actually, Milo couldn't fall asleep."),
    ("story_02.wav", MALE, "thinking",
     "Um... hello, moon? <p:200> Are you awake up there too?"),
    ("story_03.wav", FEMALE, "happy",
     "And right on cue, the moon answered with a tiny, silvery hum."),
    ("story_04.wav", MALE, "happy",
     "Hop aboard then, Milo. <p:500> We're collecting lost sleepy dreams tonight."),
    ("story_05.wav", FEMALE, "normal",
     "So Milo tiptoed past the hallway clock, which was ticking... very, very quietly."),
    ("story_06.wav", MALE, "thinking",
     "Hold on... <p:200> I think I hear a dream hiding behind that star."),
    ("story_07.wav", FEMALE, "normal",
     "It was a small dream, shaped like a warm bunny, dreaming of a carrot-shaped moon."),
    ("story_08.wav", MALE, "happy",
     "Come here, little dream. <p:500> Time to take you home."),
    ("story_09.wav", FEMALE, "normal",
     "And Milo carried it all the way back to bed, <p:900> tucked it in, and closed his eyes."),
    ("story_10.wav", FEMALE, "normal",
     "Goodnight, Milo. Goodnight, little dream. <p:900> Sweet dreams... to you too."),
]

def main():
    engine = CaramelEngine()
    for i, (name, voice, tone, text) in enumerate(LINES, 1):
        out = Path("generations") / name
        if out.exists() and out.stat().st_size > 10000:
            print(f"{i:02d} {name} exists, skipping", flush=True)
            continue
        path, seconds, took = engine.generate(
            text, voice=voice, style=tone, seed=700 + i,
            output=Path(name), best_of=4,
        )
        print(f"{i:02d} {name} voice={voice} tone={tone} {seconds:.2f}s audio in {took:.2f}s -> {path}", flush=True)

if __name__ == "__main__":
    main()
