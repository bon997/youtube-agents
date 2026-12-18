# Inside Everyday, episode 1: How your phone knows exactly where you are

Builds the finished video from ElevenLabs narration (one mp3 + alignment json per scene).

    pip install pycairo numpy soundfile
    python make_video.py <voice_dir> <output_dir>

Graphics are drawn with Cairo, music and sound effects are generated in code (no third-party assets),
and the mix is levelled to -14 LUFS.
