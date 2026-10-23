import { defineConfig } from "eslint/config";
import nextCoreWebVitals from "eslint-config-next/core-web-vitals";

export default defineConfig([{
    extends: [...nextCoreWebVitals],
    rules: {
        // Règle ajoutée par eslint-config-next 16, désactivée : charger des données dans un useEffect
        // est le schéma utilisé partout dans l'app (31 occurrences) et il fonctionne
        "react-hooks/set-state-in-effect": "off",
    },
}]);
