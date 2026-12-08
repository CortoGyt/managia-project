// Ajoute les vérifications de Testing Library (toBeInTheDocument, toHaveTextContent...) et vide le DOM après chaque test
import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

afterEach(() => {
  cleanup();
});
