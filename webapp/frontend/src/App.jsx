// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// https://github.com/galenspikes/music-generator
//
// The web instrument. This component wires state to the page: the hooks own
// the state (the patch, the library, rendering, playback settings), and each
// tab is its own component.
import React, { useEffect, useRef, useState } from "react";
import Docs from "./Docs.jsx";
import EditorRack from "./EditorRack.jsx";
import Footer from "./Footer.jsx";
import LibraryPage from "./LibraryPage.jsx";
import ListenDeck from "./ListenDeck.jsx";
import SongBar from "./SongBar.jsx";
import SongEditor from "./SongEditor.jsx";
import TabBar from "./TabBar.jsx";
import Topbar from "./Topbar.jsx";
import { ToastStack, useToasts } from "./Toast.jsx";
import { SavePresetDialog, ShortcutsDialog, WelcomeDialog } from "./dialogs.jsx";
import { getJson } from "./backend.js";
import { useAudioUnlock } from "./hooks/useAudioUnlock.js";
import { useGeneration } from "./hooks/useGeneration.js";
import { useInstrumentPreview } from "./hooks/useInstrumentPreview.js";
import { useKeyboardShortcuts } from "./hooks/useKeyboardShortcuts.js";
import { useLibrary } from "./hooks/useLibrary.js";
import { usePatch } from "./hooks/usePatch.js";
import { useSoundBank } from "./hooks/useSoundBank.js";
import { useWelcome } from "./hooks/useWelcome.js";
import { HOME_PRESET, isSongSpec } from "./util.js";

const EMPTY_VOCAB = { grooves: [], drums: {}, instruments: [], instrumentCatalog: [] };

export default function App() {
  const [params, setParams] = useState(null);
  // Grooves, drum letters (b → "Bass Drum 1") and instruments, from /api/vocab.
  const [vocab, setVocab] = useState(EMPTY_VOCAB);
  const [bootError, setBootError] = useState("");
  const [tab, setTab] = useState("listen"); // listen | library | song | editor | docs
  // Generate & Play shows the Listen tab once the take is in, unless another
  // tab was opened meanwhile.
  const listenNext = useRef(false);
  const openTab = (name) => { listenNext.current = false; setTab(name); };
  const [showSave, setShowSave] = useState(false);
  const [showHelp, setShowHelp] = useState(false);
  // Kept here rather than in the tabs, so they survive switching tabs.
  const [libraryFilter, setLibraryFilter] = useState("");
  const [rackView, setRackView] = useState({ collapsed: {}, module: "Harmony" });

  // How long the last take runs. Not part of the patch: changing the patch
  // renders it again, which would stop the player.
  const [takeSeconds, setTakeSeconds] = useState(null);

  const { toasts, push: pushToast, dismiss: dismissToast } = useToasts();
  const library = useLibrary();
  const patch = usePatch({ library, pushToast, showTab: openTab });
  const generation = useGeneration(pushToast);
  const preview = useInstrumentPreview();
  const soundBank = useSoundBank();
  const welcome = useWelcome();
  const { spec } = patch;

  useAudioUnlock();
  useKeyboardShortcuts({
    onEscape: () => { setShowHelp(false); setShowSave(false); if (welcome.show) welcome.dismiss(); },
    onTogglePlay: generation.togglePlay,
    onDownload: generation.downloadMidi,
    onToggleHelp: () => setShowHelp((v) => !v),
  });

  // Boot: the schema, vocab and library, then the user's home preset if they
  // have saved one, otherwise the opening demo song.
  useEffect(() => {
    Promise.all([
      getJson("/api/schema"),
      getJson("/api/vocab").catch(() => ({})),
      getJson("/api/songs").catch(() => ({ songs: [] })),
      getJson("/api/presets").catch(() => ({ presets: [] })),
      getJson("/api/demos").catch(() => ({ demos: [] })),
    ])
      .then(([schema, v, songs, presets, demos]) => {
        setParams(schema.params);
        setVocab({
          grooves: v.grooves || [], drums: v.drums || {},
          instruments: v.instruments || [], instrumentCatalog: v.instrument_catalog || [],
        });
        library.replace({ songs: songs.songs, presets: presets.presets, demos: demos.demos });
        patch.initialize(schema.params);
        const hasHome = (presets.presets || []).some((p) => p.name === HOME_PRESET);
        if (hasHome) patch.loadPreset(HOME_PRESET, { notify: false });
        else patch.loadSong("kiss", { notify: false });
      })
      .catch((e) => setBootError(String(e)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Always live: re-render the take shortly after any change to the spec.
  // Text and token fields commit on blur, so this won't fire mid-chord.
  useEffect(() => {
    if (!spec) return;
    let current = true; // until the spec changes again
    const id = setTimeout(async () => {
      const data = await generation.render("/api/generate", { spec });
      if (!current) return;
      if (data) {
        setTakeSeconds(Math.round(data.duration_seconds));
        if (listenNext.current) openTab("listen");
      } else if (data === null) {
        listenNext.current = false; // it failed: stay where it can be fixed
      }
    }, 320);
    return () => { current = false; clearTimeout(id); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [spec]);

  // Switching banks mid-playback would mix old audio buffers with newly
  // loaded samples: stop, and let the player reload cleanly.
  useEffect(() => {
    generation.stop();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [soundBank.url]);

  const playSong = async () => {
    if (await patch.playDraft()) listenNext.current = true;
  };

  if (!spec || !params) {
    return <div className="boot">{bootError ? `error: ${bootError}` : "booting the rack…"}</div>;
  }

  // A song brings its own chords and lengths, so the controls for those are
  // greyed out while one is loaded. `seconds` shows the song's real length.
  const isSong = isSongSpec(spec);
  const shownSpec = isSong && takeSeconds ? { ...spec, seconds: takeSeconds } : spec;

  return (
    <div className="rack">
      <Topbar bpm={spec.bpm} onBpmChange={patch.setField("bpm")} soundBank={soundBank}
        onNewTake={() => patch.setField("seed")(Math.floor(Math.random() * 999999))}
        status={generation.status} elapsed={generation.elapsed} onHelp={() => setShowHelp(true)} />

      <ToastStack toasts={toasts} onDismiss={dismissToast} />

      <TabBar tab={tab} onTab={openTab} />

      <SongBar title={patch.title} onNew={patch.newPatch} onSave={() => setShowSave(true)}
        onReset={patch.resetDefaults} onExport={patch.exportSettings}
        onImport={patch.importSettings} />

      <ListenDeck hidden={tab !== "listen"} generation={generation}
        previewPlayerRef={preview.playerRef} soundFontUrl={soundBank.url}
        isSong={isSong} onChart={patch.setField("keys")} />

      {tab === "library" && (
        <LibraryPage library={library} filter={libraryFilter} onFilterChange={setLibraryFilter}
          currentSong={patch.currentSong} onOpenSong={patch.loadSong} onOpenDemo={patch.loadDemo}
          onOpenPreset={patch.loadPreset} pushToast={pushToast} />
      )}

      {tab === "editor" && (
        <EditorRack params={params} spec={shownSpec} isSong={isSong} setField={patch.setField}
          view={rackView} onViewChange={setRackView} ctx={{ vocab, preview }} />
      )}

      {tab === "song" && (
        <SongEditor
          draft={patch.draft}
          source={spec.song_yaml || spec.song}
          onOpen={patch.openDraft}
          onEdit={patch.editDraft}
          instruments={vocab.instruments}
          params={params}
          onPlay={playSong}
          onSave={patch.saveDraft}
        />
      )}

      {tab === "docs" && <Docs spec={spec} isSong={isSong} setField={patch.setField} setTab={openTab} />}

      {showSave && (
        <SavePresetDialog spec={spec} onClose={() => setShowSave(false)}
          onSaved={(title) => { patch.markSaved(title); return library.refreshPresets(); }}
          pushToast={pushToast} />
      )}

      {welcome.show && (
        <WelcomeDialog onDismiss={welcome.dismiss}
          onPlayDemo={() => { welcome.dismiss(); openTab("listen"); }}
          onStartFresh={() => { welcome.dismiss(); patch.newPatch(); }} />
      )}

      {showHelp && <ShortcutsDialog onClose={() => setShowHelp(false)} />}

      <Footer paramCount={params.length} />
    </div>
  );
}
