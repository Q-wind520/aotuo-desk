import { mount } from "@vue/test-utils";
import ElementPlus from "element-plus";
import { createPinia } from "pinia";
import { describe, it, expect } from "vitest";
import App from "../App.vue";

class ResizeObserverStub {
  observe() {}
  disconnect() {}
}
(globalThis as any).ResizeObserver = ResizeObserverStub;

describe("App", () => {
  it("renders the console title", () => {
    const w = mount(App, { global: { plugins: [ElementPlus, createPinia()] } });
    expect(w.text()).toContain("账号");
  });
});
