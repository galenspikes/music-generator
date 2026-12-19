"""storage: songs, presets and theory demos on disk, as the web app lists,
loads and saves them. Every name that reaches the filesystem is slugified and
checked, so a name from an HTTP path can't escape its directory.

The directories are module globals; these tests point them at temp folders."""

import json

import pytest
import yaml

from musicgen import paths
from musicgen.ground import HOME
from musicgen.web import storage
from musicgen.web.storage import StorageError


@pytest.fixture
def presets_dir(tmp_path, monkeypatch):
    d = tmp_path / "presets" / "user"
    monkeypatch.setattr(storage, "PRESETS_DIR", d)
    return d


@pytest.fixture
def songs(tmp_path, monkeypatch):
    """Empty built-in and user song folders; returns a writer for either."""
    builtin, user = tmp_path / "songs", tmp_path / "songs" / "user"
    builtin.mkdir()
    monkeypatch.setattr(storage, "SONGS_DIR", builtin)
    monkeypatch.setattr(storage, "USER_SONGS_DIR", user)

    def write(name, doc, *, user_song=False):
        folder = user if user_song else builtin
        folder.mkdir(exist_ok=True)
        text = doc if isinstance(doc, str) else yaml.safe_dump(doc)
        (folder / f"{name}.yml").write_text(text)
        return folder / f"{name}.yml"
    return write


SECTION = {"name": "A", "keys": "C::maj7"}


# --- names ------------------------------------------------------------------------

@pytest.mark.parametrize("name, slug", [
    ("four_organs", "four_organs"),      # song filenames round-trip unchanged
    ("Kiss", "kiss"),
    ("My Cool Groove!", "my-cool-groove"),
    ("Test!@#$%Preset", "test-preset"),
    ("  spaced  ", "spaced"),
    ("--a--b--", "a-b"),
    ("", "untitled"),
    ("!!!", "untitled"),
    ("../../../etc/passwd", "etc-passwd"),
])
def test_slugify(name, slug):
    assert storage.slugify(name) == slug


# --- songs ------------------------------------------------------------------------

class TestSongs:
    def test_the_bundled_songs_list_with_titles(self):
        by_name = {s["name"]: s for s in storage.list_songs()}
        assert by_name["kiss"]["title"].startswith("Kiss On My List")
        assert by_name["kiss"]["user"] is False

    def test_user_songs_list_first_and_shadow_built_ins(self, songs):
        songs("b", {"title": "Bravo"})
        songs("a", {"title": "Alpha"})
        songs("b", {"title": "My Bravo"}, user_song=True)
        assert [(s["title"], s["user"]) for s in storage.list_songs()] == [
            ("My Bravo", True), ("Alpha", False)]

    def test_a_listing_reads_real_yaml(self, songs):
        songs("folded", "title: 'Quoted: Title'\ndescription: >\n  spans\n  lines\n")
        (song,) = storage.list_songs()
        assert (song["title"], song["description"]) == ("Quoted: Title", "spans lines")

    @pytest.mark.parametrize("text", ["title: [unclosed", "- a list"])
    def test_an_unreadable_song_still_lists_under_its_filename(self, songs, text):
        songs("odd", text)
        assert storage.list_songs() == [
            {"name": "odd", "title": "odd", "description": "", "user": False}]

    def test_load_song_flattens_the_document_into_a_play_spec(self, songs):
        songs("tune", {
            "tempo": 96, "soundfont": "x.sf2",
            "defaults": {
                "instrument": "epiano", "voices": {"bass": 33, "soprano": "vox"},
                "bass": {"style": "octaves", "step": 0.5}, "satb": "arpeggio",
                "chord_length": "h",
                "perc": {"main": "qb", "interrupters": ["qc"], "fill_rate": 0.2}},
            "sections": [{"name": "A", "keys": "C, F", "repeat": 2},
                         {"name": "B", "keys": "G"}, {"name": "C"}],
        })
        assert storage.load_song("tune") == {
            "song": "songs/tune.yml", "bpm": 96, "sf2": "x.sf2", "instrument": "epiano",
            "voice_instrument": ["bass=33", "soprano=vox"],
            "bass_style": "octaves", "bass_step": 0.5, "satb_style": "arpeggio",
            "chord_len": "h", "perc_main": "qb", "perc_interrupters": ["qc"],
            "perc_fill_rate": 0.2, "keys": "C, F, C, F, G",
            # what the song leaves unsaid is stated too, so nothing from the
            # patch loaded before it stays on the rack
            "swing": 0.0, "pan_spread": 0.0, "bass_lock_kick": False, "no_perc": False,
            "perc_ghost_rate": 0.0, "perc_ghost_note": "c", "perc_pocket": None,
            "chords": ["triads", "sevenths"], "chords_order": "roundrobin",
            "counterpoint_step": 0.5, "counterpoint_suspension_prob": 0.3,
            "counterpoint_anticipation_prob": 0.25, "voicing": "satb",
            "chord_interrupters": [], "chord_fill_rate": 0.0, "perc_main_key": None,
            "perc_intr_keys": [], "perc_stages": [], "perc_fill_curve": None,
        }

    def test_a_feel_shows_up_as_the_values_it_stands_for(self, songs):
        songs("felt", {"defaults": {"feel": "funk", "swing": 0.3}, "sections": [SECTION]})
        spec = storage.load_song("felt")
        assert (spec["swing"], spec["bass_lock_kick"]) == (0.3, True)  # explicit swing wins
        assert (spec["perc_ghost_rate"], spec["perc_pocket"]) == (0.22, "c:0.015,d:0.015")

    def test_a_bare_song_is_its_path_and_the_ground_state(self, songs):
        songs("bare", {"title": "Bare"})
        spec = storage.load_song("bare")
        assert (spec["song"], spec["bpm"], spec["instrument"], spec["perc_main"]) == (
            "songs/bare.yml", HOME.bpm, HOME.instrument, "")
        assert "keys" not in spec

    @pytest.mark.parametrize("ref", [
        "songs/tune.yml", "songs/user/tune.yml", "/Users/someone/repo/songs/tune.yml"])
    def test_a_song_is_found_by_name_when_its_path_is_from_elsewhere(self, songs, ref):
        path = songs("tune", {"sections": [SECTION]})
        assert storage.song_file(ref) == path

    def test_a_song_that_exists_is_found_by_its_path(self, songs, tmp_path):
        songs("tune", {"sections": [SECTION]})
        other = tmp_path / "tune.yml"
        other.write_text("{}")
        assert storage.song_file(str(other)) == other
        assert storage.song_file("songs/kiss.yml") == paths.REPO_ROOT / "songs" / "kiss.yml"

    def test_a_song_that_is_nowhere_is_a_storage_error(self, songs):
        with pytest.raises(StorageError, match="Song 'gone' not found"):
            storage.song_file("songs/gone.yml")

    def test_loaded_songs_say_where_they_are_the_same_way_everywhere(self, monkeypatch, tmp_path):
        # in the browser, user songs live outside the repository
        monkeypatch.setattr(storage, "USER_SONGS_DIR", tmp_path)
        (tmp_path / "mine.yml").write_text("sections: [{name: a, keys: C}]")
        for name, ref in (("mine", "songs/user/mine.yml"), ("kiss", "songs/kiss.yml")):
            assert storage.load_song(name)["song"] == ref
            assert storage.song_file(ref).stem == name

    def test_a_song_with_bad_defaults_is_a_storage_error(self, songs):
        songs("odd", {"defaults": {"feel": "nope"}, "sections": [SECTION]})
        with pytest.raises(StorageError, match="Unknown feel"):
            storage.load_song("odd")

    def test_load_song_raw_is_the_whole_document(self, songs):
        doc = {"title": "Raw", "sections": [SECTION]}
        songs("raw", doc)
        assert storage.load_song_raw("raw") == doc

    def test_a_non_mapping_song_reads_as_empty(self, songs):
        songs("list", "- a\n- b\n")
        assert storage.load_song_raw("list") == {}

    @pytest.mark.parametrize("load", [storage.load_song, storage.load_song_raw])
    def test_a_missing_or_broken_song_is_a_storage_error(self, songs, load):
        songs("broken", "title: [unclosed")
        with pytest.raises(StorageError, match="not found"):
            load("nope")
        with pytest.raises(StorageError, match="Failed to parse"):
            load("broken")

    def test_a_saved_user_song_shadows_the_built_in(self, songs):
        songs("tune", {"title": "Built-in", "sections": [SECTION]})
        doc = {"title": "Mine", "sections": [SECTION]}
        saved = storage.save_user_song("Tune", doc)
        assert (saved["name"], saved["user"]) == ("tune", True)
        assert storage.load_song_raw("tune") == doc

    @pytest.mark.parametrize("doc", [{}, {"sections": []}, "not a song"])
    def test_a_user_song_needs_a_section(self, songs, doc):
        with pytest.raises(StorageError, match="at least one section"):
            storage.save_user_song("x", doc)

    def test_songs_with_different_titles_never_share_a_file(self, songs):
        songs("yesterday", {"title": "Yesterday", "sections": [SECTION]})
        titles = ["Groove #1", "Groove 1", "夜", "朝", "Yesterday", "x" * 300]
        names = [storage.save_song_as_titled({"title": t, "sections": [SECTION]})["name"]
                 for t in titles]
        assert names == ["groove-1", "groove-1-2", "untitled", "untitled-2", "yesterday-2",
                         "x" * 80]
        mine = {s["title"] for s in storage.list_songs() if s["user"]}
        assert mine == set(titles)
        assert "yesterday" in {s["name"] for s in storage.list_songs() if not s["user"]}

    def test_a_song_takes_the_place_of_another_only_when_told_to(self, songs):
        def save(keys, **kwargs):
            doc = {"title": " Tune ", "sections": [{"name": "A", "keys": keys}]}
            return storage.save_song_as_titled(doc, **kwargs)
        saved = save("C")
        assert (saved["name"], saved["title"]) == ("tune", "Tune")
        for replace in (None, "another"):
            with pytest.raises(storage.TitleTakenError) as info:
                save("F", replace=replace)
            assert info.value.name == "tune"
        assert storage.load_song("tune")["keys"] == "C"
        assert save("G", replace="tune")["name"] == "tune"
        assert storage.load_song("tune")["keys"] == "G"

    def test_a_song_saved_under_a_new_title_leaves_the_old_one(self, songs):
        storage.save_song_as_titled({"title": "One", "sections": [SECTION]})
        saved = storage.save_song_as_titled({"title": "Two", "sections": [SECTION]}, replace="one")
        assert saved["name"] == "two"
        assert {s["name"] for s in storage.list_songs()} == {"one", "two"}

    def test_a_song_without_a_title_gets_one(self, songs):
        assert storage.save_song_as_titled({"sections": [SECTION]})["title"] == "Untitled song"

    def test_a_user_song_cannot_be_written_outside_its_folder(self, songs, tmp_path):
        saved = storage.save_user_song("../../evil", {"sections": [SECTION]})
        assert saved["name"] == "evil"
        assert not (tmp_path / "evil.yml").exists()


# --- presets ----------------------------------------------------------------------

class TestPresets:
    def test_save_load_list_delete(self, presets_dir):
        saved = storage.save_preset("My Groove", {"keys": "C::maj7"}, title="My Groove",
                                    description="warm")
        assert (presets_dir / "my-groove.json").exists()  # the name is slugified
        assert storage.load_preset("my groove") == {"keys": "C::maj7"}
        assert storage.list_presets() == [{"name": "my-groove", "title": "My Groove",
                                           "description": "warm", "saved": saved["saved"]}]
        storage.delete_preset("My Groove")
        assert storage.list_presets() == []
        with pytest.raises(StorageError, match="not found"):
            storage.load_preset("my-groove")

    def test_presets_with_different_titles_never_share_a_file(self, presets_dir):
        storage.save_preset(storage.HOME_PRESET, {"bpm": 1}, title="Groove 1")
        names = [storage.save_preset_as_titled(t, {"bpm": i})["name"]
                 for i, t in enumerate(["Groove #1", "Groove 1", "Home"])]
        assert names == ["groove-1", "groove-1-2", "home-2"]
        assert storage.load_preset("home") == {"bpm": 1}
        (presets_dir / "broken.json").write_text("{not json")  # not listed, still there
        assert storage.save_preset_as_titled("Broken", {})["name"] == "broken-2"

    def test_a_preset_takes_the_place_of_another_only_when_told_to(self, presets_dir):
        storage.save_preset_as_titled("Groove", {"bpm": 90})
        with pytest.raises(storage.TitleTakenError) as info:
            storage.save_preset_as_titled("Groove", {"bpm": 100})
        assert storage.load_preset("groove") == {"bpm": 90}
        storage.save_preset_as_titled("Groove", {"bpm": 100}, replace=info.value.name)
        assert storage.load_preset("groove") == {"bpm": 100}
        with pytest.raises(StorageError, match="needs a name"):
            storage.save_preset_as_titled("  ", {})

    def test_the_title_defaults_to_the_name(self, presets_dir):
        assert storage.save_preset("plain", {})["title"] == "plain"

    OLD_RACK = {"chords": ["triads"], "counterpoint_step": 0.5, "perc_interrupters": ["sb"]}

    @pytest.mark.parametrize("inline", [False, True])
    def test_an_old_preset_of_a_song_keeps_the_songs_sound(self, presets_dir, songs, inline):
        # Saved when these controls did nothing to a song: they hold whatever
        # the rack had, which would now change it.
        path = songs("tune", {"defaults": {"counterpoint": {"step": 0.25}, "chords": ["ninths"]},
                              "sections": [SECTION]})
        source = {"song_yaml": path.read_text()} if inline else {"song": str(path)}
        saved = storage.save_preset("old", {**source, "bpm": 90, **self.OLD_RACK})
        del saved["version"]
        (presets_dir / "old.json").write_text(json.dumps(saved))
        spec = storage.load_preset("old")
        assert (spec["chords"], spec["counterpoint_step"], spec["perc_interrupters"]) == (
            ["ninths"], 0.25, [])
        assert spec["bpm"] == 90  # this one always worked

    def test_a_new_preset_of_a_song_keeps_its_changes(self, presets_dir, songs):
        spec = {"song": str(songs("tune", {"sections": [SECTION]})), **self.OLD_RACK}
        storage.save_preset("new", spec)
        assert storage.load_preset("new").items() >= spec.items()

    def test_what_a_preset_of_a_song_leaves_unsaid_is_the_songs_own(self, presets_dir, songs):
        # Saved before there was a swing control, say: any other value would
        # count as a change to the song.
        ref = str(songs("tune", {"defaults": {"swing": 0.3, "bass": {"lock_kick": True}},
                                 "sections": [SECTION]}))
        storage.save_preset("partial", {"song": ref, "bpm": 90})
        own = {k: v for k, v in storage.load_song("tune").items() if k not in ("song", "keys")}
        assert (own["swing"], own["bass_lock_kick"]) == (0.3, True)
        assert storage.load_preset("partial") == {**own, "song": ref, "bpm": 90}

    def test_a_version_2_preset_drops_only_what_did_nothing_then(self, presets_dir, songs):
        spec = {"song": str(songs("tune", {"sections": [SECTION]})), **self.OLD_RACK,
                "voicing": "dense", "perc_main_key": "funk:4/4:med", "perc_stages": ["4:qb"]}
        saved = {**storage.save_preset("v2", spec), "version": 2}
        (presets_dir / "v2.json").write_text(json.dumps(saved))
        loaded = storage.load_preset("v2")
        assert {name: loaded[name] for name in self.OLD_RACK} == self.OLD_RACK
        assert (loaded["voicing"], loaded["perc_main_key"], loaded["perc_stages"]) == ("satb", None, [])

    @pytest.mark.parametrize("source", [{}, {"song": None}, {"song": "/no/such/song.yml"}])
    def test_other_old_presets_load_as_they_are(self, presets_dir, source):
        presets_dir.mkdir(parents=True)
        spec = {**source, **self.OLD_RACK}
        (presets_dir / "old.json").write_text(json.dumps({"spec": spec}))
        assert storage.load_preset("old") == spec

    def test_deleting_a_missing_preset_is_fine(self, presets_dir):
        storage.delete_preset("never-existed")

    def test_unreadable_presets_are_skipped_in_the_list(self, presets_dir):
        storage.save_preset("good", {})
        (presets_dir / "broken.json").write_text("{not json")
        (presets_dir / "list.json").write_text("[1, 2]")
        assert [p["name"] for p in storage.list_presets()] == ["good"]

    @pytest.mark.parametrize("text, match", [
        ("{not json", "Failed to load"), ("[1, 2]", "not a preset file")])
    def test_an_unreadable_preset_is_a_storage_error(self, presets_dir, text, match):
        presets_dir.mkdir(parents=True)
        (presets_dir / "bad.json").write_text(text)
        with pytest.raises(StorageError, match=match):
            storage.load_preset("bad")

    def test_an_unserializable_spec_is_a_storage_error(self, presets_dir):
        with pytest.raises(StorageError, match="Failed to save"):
            storage.save_preset("x", {"keys": object()})

    def test_a_preset_cannot_be_written_outside_its_folder(self, presets_dir, tmp_path):
        storage.save_preset("../../escaped", {"keys": "C"})
        assert not (tmp_path / "escaped.json").exists()
        assert [p.name for p in presets_dir.glob("*.json")] == ["escaped.json"]

    def test_a_traversal_name_reads_nothing(self, presets_dir):
        with pytest.raises(StorageError, match="not found"):
            storage.load_preset("../../../etc/passwd")

    def test_a_percussion_library_from_another_machine_is_dropped(self, presets_dir, tmp_path):
        here = tmp_path / "lib.json"
        here.write_text("{}")
        storage.save_preset("there", {"keys": "C", "perc_lib": "/Users/someone/lib.json"})
        storage.save_preset("here", {"keys": "C", "perc_lib": str(here)})
        assert storage.load_preset("there") == {"keys": "C"}
        assert storage.load_preset("here")["perc_lib"] == str(here)

    def test_the_bundled_preset_works_on_any_machine(self):
        file = paths.PRESETS_DIR / "user" / "kiss-slow.json"
        spec = json.loads(file.read_text(encoding="utf-8"))["spec"]
        assert spec["song"] == "songs/kiss.yml"
        assert not [v for v in spec.values() if isinstance(v, str) and v.startswith("/")]


# --- theory demos -----------------------------------------------------------------

class TestDemos:
    @pytest.fixture
    def demos_file(self, tmp_path, monkeypatch):
        path = tmp_path / "demos.json"
        monkeypatch.setattr(storage, "THEORY_DEMOS_PATH", path)
        monkeypatch.setattr(storage, "_DEMOS_CACHE", None)

        def write(*args_lists):
            path.write_text(json.dumps({"demos": [
                {"slug": f"d{i}", "title": f"Demo {i}", "category": "c",
                 "description": "d", "args": args}
                for i, args in enumerate(args_lists)]}))
        return write

    def test_a_demos_spec_is_its_non_default_flags(self, demos_file):
        demos_file(["--keys", "C::maj7", "--bpm", "90"])
        (demo,) = storage.list_demos()
        assert demo == {"name": "d0", "title": "Demo 0", "category": "c",
                        "description": "d", "args": ["--keys", "C::maj7", "--bpm", "90"],
                        "spec": {"keys": "C::maj7", "bpm": 90}}

    def test_demos_are_read_once_and_handed_out_as_copies(self, demos_file):
        demos_file(["--bpm", "90"])
        first = storage.list_demos()
        first[0]["spec"]["bpm"] = 1
        demos_file(["--bpm", "100"])  # not re-read
        assert storage.list_demos()[0]["spec"] == {"bpm": 90}

    def test_a_demo_with_bad_flags_is_a_storage_error(self, demos_file):
        demos_file(["--no-such-flag"])
        with pytest.raises(StorageError, match="Invalid demo arguments"):
            storage.list_demos()
