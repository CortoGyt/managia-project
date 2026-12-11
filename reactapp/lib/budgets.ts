/**
 * Conversions entre l'affichage des budgets (euros, pourcentages, taux saisis avec
 * une virgule) et les unités entières de l'API (centimes, points de base, micros).
 */

export const formaterEuros = (centimes: number): string =>
  (centimes / 100).toLocaleString("fr-FR", { style: "currency", currency: "EUR" });

export const formaterMois = (mois: string): string => {
  const [annee, numero] = mois.split("-").map(Number);
  return new Date(annee, numero - 1, 1).toLocaleDateString("fr-FR", { month: "long", year: "numeric" });
};

export const lireNombre = (texte: string): number => Number(texte.replace(",", ".").trim());

export const eurosEnCentimes = (texte: string): number | null => {
  const valeur = lireNombre(texte);
  if (!Number.isFinite(valeur) || valeur < 0) return null;
  return Math.round(valeur * 100);
};

export const pourcentEnPointsDeBase = (texte: string): number | null => {
  const valeur = lireNombre(texte);
  if (!Number.isFinite(valeur) || valeur < 0) return null;
  return Math.round(valeur * 100);
};

export const tauxEnMicros = (texte: string): number | null => {
  const valeur = lireNombre(texte);
  if (!Number.isFinite(valeur) || valeur <= 0) return null;
  return Math.round(valeur * 1_000_000);
};

export const centimesEnTexte = (centimes: number): string => (centimes / 100).toFixed(2).replace(".", ",");
export const pointsDeBaseEnTexte = (pointsDeBase: number): string => (pointsDeBase / 100).toString().replace(".", ",");
export const microsEnTexte = (micros: number): string => (micros / 1_000_000).toString().replace(".", ",");

export const pourcentageUtilise = (ligne: { engage_centimes: number; plafond_centimes: number }): number => {
  if (ligne.plafond_centimes <= 0) return 100;
  return Math.min(100, Math.round((ligne.engage_centimes / ligne.plafond_centimes) * 100));
};
