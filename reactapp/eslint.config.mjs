import { defineConfig } from "eslint/config";
import nextCoreWebVitals from "eslint-config-next/core-web-vitals";

export default defineConfig([{
    extends: [...nextCoreWebVitals],
    rules: {
        // Règle ajoutée par eslint-config-next 16 : 33 motifs existants à reprendre plus tard
        "react-hooks/set-state-in-effect": "warn",
    },
}]);
