import sounddevice as sd
from array import array
from pocketsphinx import Decoder

mic = 1

d = Decoder(lm=None, loglevel="ERROR")

d.add_word("oishee", "OY SH IY")
d.add_word("oshee", "OW SH IY")

d.add_kws("test", "auris_calls.kws")
d.activate_search("test")

for phrase in [
    "Hey Oishi!",
    "Oishi is coming tomorrow",
    "Hey Oishi!"
]:
    d.start_utt()
    peak = 0

    with sd.RawInputStream(
        device=mic,
        samplerate=16000,
        channels=1,
        dtype="int16",
        blocksize=320
    ) as src:

        print("\nSay now:", phrase, flush=True)

        for _ in range(35):
            audio = bytes(src.read(1600)[0])
            peak = max(peak, max(map(abs,array("h",audio))))
            d.process_raw(audio,False,False)

    d.end_utt()

    hits = [
        (m.word.strip(),m.start_frame,m.end_frame)
        for m in d.seg()
    ] if d.hyp() else []

    print("Mic level:", peak)
    print("Recognised:", hits)
