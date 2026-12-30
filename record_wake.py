"""Guided local recording for an experimental personal wake model."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile

import numpy as np
import sounddevice as sd
import soundfile as sf

from somi import settings
from somi.devices import configure_input, read_input

RATE = 16000
WAKE = ("wake", "Hey Somi")
ROOM = ("room", "Stay quiet for room sound")
TRAIN = [
    WAKE, ("negative", "I think so"), WAKE, ("question", "Hey Somi, what time is it?"),
    ("negative", "Can you set a timer?"), WAKE, ROOM, ("negative", "Hey Simon"),
    ("question", "Hey Somi, tell me a joke"), WAKE, ("negative", "Show me the weather"),
    ("negative", "That sounds good to me"),
]
TEST = [WAKE, ("question", "Hey Somi, how are you?"), ("negative", "I think so"),
        ("question", "Hey Somi, what day is it?"), ("negative", "Tell me something"), ROOM]
PROMPTS = TRAIN + TEST


def clip_path(root, index):
    split = "train" if index < len(TRAIN) else "test"
    return root / split / f"{index:02d}-{PROMPTS[index][0]}.wav"


def capture_clip(room):
    with sd.RawInputStream(channels=1, samplerate=RATE, dtype="int16", blocksize=640) as stream:
        blocks = []
        for _ in range(100):
            data, overflow = read_input(stream, 640)
            if overflow:
                raise ValueError("Input overflow. Please try again.")
            blocks.append(bytes(data))
    samples = np.frombuffer(b"".join(blocks), dtype=np.int16)
    if not room and np.max(np.abs(samples.astype(float))) < 100:
        raise ValueError("Too quiet. Check the microphone and try again.")
    return samples


def save_clip(path, samples):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        staged = Path(tmp) / "clip.wav"
        sf.write(staged, samples, RATE, subtype="PCM_16")
        staged.replace(path)


def main():
    import tkinter as tk
    from tkinter import ttk, messagebox

    window = tk.Tk()
    window.title("Somi  /  Voice setup")
    window.configure(bg="#101928")
    window.resizable(False, False)
    try:
        configure_input()
    except sd.PortAudioError:
        messagebox.showerror("Somi", "Reconnect your configured microphone and reopen this window.")
        window.destroy()
        return
    root = settings.config_dir() / "wake-training"
    index = next((i for i in range(len(PROMPTS)) if not clip_path(root, i).exists()), len(PROMPTS))
    pool = ThreadPoolExecutor(1)

    def label(size, color, text=""):
        item = tk.Label(window, font=("Segoe UI", size), fg=color, bg="#101928", text=text)
        item.pack(pady=6, padx=24)
        return item

    label(11, "#88ded2", "SOMI    /    " + sd.query_devices(kind="input")["name"])
    progress = ttk.Progressbar(window, length=500, maximum=len(PROMPTS))
    progress.pack(pady=8)
    step = label(11, "#afc2db")
    prompt = label(19, "white")
    status = label(11, "#88ded2")
    actions = tk.Frame(window, bg="#101928")
    actions.pack(pady=10)

    def refresh():
        complete = index == len(PROMPTS)
        progress["value"] = index
        step["text"] = f"{len(PROMPTS)} clips saved" if complete else f"Clip {index + 1} of {len(PROMPTS)}"
        prompt["text"] = "Ready for training" if complete else PROMPTS[index][1]
        status["text"] = ("Close this window and tell Codex you’re done." if complete else
                          "Press Record, then speak once at your normal pace.")
        record["state"] = "disabled" if complete else "normal"
        back["state"] = "normal" if index else "disabled"

    def finish(job):
        nonlocal index
        if not job.done():
            window.after(80, finish, job)
            return
        try:
            save_clip(clip_path(root, index), job.result())
        except (ValueError, OSError, RuntimeError, sd.PortAudioError) as error:
            refresh()
            status["text"] = str(error) if isinstance(error, ValueError) else "Check input and storage. Try again."
            return
        index += 1
        refresh()

    def start():
        record["state"] = back["state"] = "disabled"
        status["text"] = "Recording for 4 seconds…"
        window.update_idletasks()
        job = pool.submit(capture_clip, PROMPTS[index][0] == "room")
        window.after(80, finish, job)

    def previous():
        nonlocal index
        index -= 1
        refresh()

    back = ttk.Button(actions, text="Previous", command=previous)
    back.pack(side="left", padx=6)
    record = tk.Button(actions, text="Record   •   4 seconds", command=start, bg="#88ded2",
                       fg="#101928", padx=18, pady=6, font=("Segoe UI", 11, "bold"))
    record.pack(side="left", padx=6)
    label(10, "#afc2db", "Local WAV files only. Recording again replaces that clip.\n" + str(root))
    refresh()
    window.mainloop()
    pool.shutdown(wait=True)


if __name__ == "__main__":
    main()
