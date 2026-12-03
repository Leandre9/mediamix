// @vitest-environment jsdom
import { describe, expect, it } from "vitest";
import { renderApp } from "./app";

describe("renderApp", () => {
  it("renders a main landmark with the product heading", () => {
    const root = document.createElement("div");
    renderApp(root);

    const main = root.querySelector("main");
    expect(main).not.toBeNull();
    expect(main?.querySelector("h1")?.textContent).toBe("MediaMix");
  });
});
