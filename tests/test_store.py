"""The desktop app's saved transcripts: round trip, names on export, interrupted runs."""
from gui.store import Entry, Store
from transcriber.model import Segment, Transcript, Word


def _transcript():
    return Transcript(language="es", duration=12.5, model="small", segments=[
        Segment(0.0, 2.0, "Hola", speaker="Speaker 1", words=[Word(0.0, 0.5, "Hola", 0.9, "Speaker 1")]),
        Segment(2.5, 4.0, "Buenas", speaker="Speaker 2"),
    ])


def test_round_trip(tmp_path):
    st = Store(tmp_path)
    e = Entry(path="/x/a.mp3", status="done", names={"Speaker 1": "Ana"}, edited=[1],
              transcript=_transcript())
    st.save(e); st.save_order([e])
    (back,) = Store(tmp_path).load()
    assert back.id == e.id and back.names == {"Speaker 1": "Ana"} and back.edited == [1]
    assert back.transcript.to_dict() == e.transcript.to_dict()


def test_named_transcript_applies_names_without_changing_original():
    e = Entry(path="a.wav", names={"Speaker 1": "Ana"}, transcript=_transcript())
    t = e.named_transcript()
    assert [s.speaker for s in t.segments] == ["Ana", "Speaker 2"]
    assert t.segments[0].words[0].speaker == "Ana"
    assert e.transcript.segments[0].speaker == "Speaker 1"


def test_interrupted_run_comes_back_stopped(tmp_path):
    st = Store(tmp_path)
    e = Entry(path="a.wav", status="running")
    st.save(e); st.save_order([e])
    assert Store(tmp_path).load()[0].status == "stopped"


def test_delete(tmp_path):
    st = Store(tmp_path)
    a, b = Entry(path="a.wav", status="done"), Entry(path="b.wav", status="done")
    for x in (a, b):
        st.save(x)
    st.delete(a); st.save_order([b])
    assert [x.path for x in Store(tmp_path).load()] == ["b.wav"]
