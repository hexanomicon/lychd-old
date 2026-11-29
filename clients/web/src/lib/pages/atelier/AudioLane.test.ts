import { act, cleanup, fireEvent, render, screen } from "@testing-library/svelte";
import { afterEach, expect, it, vi } from "vitest";
import AudioLane from "./AudioLane.svelte";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

it("shows a playback failure only for the currently selected file", async () => {
  vi.stubGlobal("URL", class extends URL {
    static override createObjectURL(file: Blob | MediaSource) { return file instanceof File ? "blob:" + file.name : "blob:audio"; }
    static override revokeObjectURL() {}
  });
  const play = vi.spyOn(HTMLMediaElement.prototype, "play");
  render(AudioLane, { name: "Music" });

  async function audition(filename: string) {
    const file = new File([], filename);
    await fireEvent.change(screen.getByLabelText("Choose Music audio"), {
      target: { files: [file] },
    });
    let reject!: () => void;
    play.mockReturnValueOnce(new Promise<void>((_, fail) => { reject = fail; }));
    await fireEvent.click(screen.getByRole("button", { name: "Audition Music: " + filename }));
    return reject;
  }

  const rejectOld = await audition("first.wav");
  const rejectCurrent = await audition("second.wav");
  await act(() => rejectOld());
  expect(screen.queryByRole("alert")).toBeNull();
  await act(() => rejectCurrent());
  expect(screen.getByRole("alert").textContent).toBe("Cannot play this file.");
});
