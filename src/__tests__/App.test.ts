import { mount } from "@vue/test-utils";
import ElementPlus from "element-plus";
import { describe, it, expect } from "vitest";
import App from "../App.vue";

describe("App", () => {
  it("renders the console title", () => {
    const w = mount(App, { global: { plugins: [ElementPlus] } });
    expect(w.text()).toContain("账号");
  });
});
