import { cleanup, fireEvent, render, screen } from "@testing-library/svelte";
import { afterEach, expect, it } from "vitest";
import { createLocalFiles } from "../state/local-files.svelte";
import WorkTools from "./WorkTools.svelte";

afterEach(cleanup);

it("keeps a mixed selection's read error visible while opening its valid files in order", async () => {
  const files = createLocalFiles();
  await files.open(new File(["original"], "prior.txt"));
  files.current!.draft = "unsaved";
  render(WorkTools, { active: "files", files });
  await fireEvent.change(screen.getByLabelText("Open text files"), {
    target: { files: [new File(["\0"], "binary"), new File(["one"], "one.txt"), new File(["two"], "two.txt")] },
  });
  await screen.findByRole("heading", { name: "two.txt" });
  expect(files.all.map((file) => file.name)).toEqual(["prior.txt", "one.txt", "two.txt"]);
  expect(files.all[0]?.draft).toBe("unsaved");
  expect(screen.getByRole("status").textContent).toContain("binary: Could not read this file as UTF-8 text.");
});
