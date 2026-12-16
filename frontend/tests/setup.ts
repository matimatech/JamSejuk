import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

afterEach(() => {
  cleanup();
  window.localStorage.clear();
  document.cookie.split(";").forEach((c) => {
    const eqPos = c.indexOf("=");
    const name = (eqPos > -1 ? c.slice(0, eqPos) : c).trim();
    if (name) {
      document.cookie = `${name}=;expires=Thu, 01 Jan 1970 00:00:00 GMT;path=/`;
    }
  });
});
