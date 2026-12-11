import { describe, expect, it } from "vitest";
import {
  centimesEnTexte,
  eurosEnCentimes,
  microsEnTexte,
  pointsDeBaseEnTexte,
  pourcentageUtilise,
  pourcentEnPointsDeBase,
  tauxEnMicros,
} from "./budgets";

describe("Conversions des budgets", () => {
  it("lit les saisies avec virgule ou point et refuse les valeurs invalides", () => {
    expect(eurosEnCentimes("12,5")).toBe(1250);
    expect(eurosEnCentimes(" 0.07 ")).toBe(7);
    expect(eurosEnCentimes("-1")).toBeNull();
    expect(eurosEnCentimes("abc")).toBeNull();
    expect(pourcentEnPointsDeBase("15")).toBe(1500);
    expect(tauxEnMicros("0,92")).toBe(920_000);
    expect(tauxEnMicros("0")).toBeNull();
  });

  it("affiche les unités de l'API avec une virgule", () => {
    expect(centimesEnTexte(50_000)).toBe("500,00");
    expect(pointsDeBaseEnTexte(1250)).toBe("12,5");
    expect(microsEnTexte(920_000)).toBe("0,92");
  });

  it("borne le pourcentage utilisé à 100, et vaut 100 sans plafond", () => {
    expect(pourcentageUtilise({ engage_centimes: 2_500, plafond_centimes: 10_000 })).toBe(25);
    expect(pourcentageUtilise({ engage_centimes: 20_000, plafond_centimes: 10_000 })).toBe(100);
    expect(pourcentageUtilise({ engage_centimes: 0, plafond_centimes: 0 })).toBe(100);
  });
});
