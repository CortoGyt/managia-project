import { InfosLegalesFormulaire, Organisme, OrganisationFormData } from "./types";

export const INFOS_LEGALES_VIDES: InfosLegalesFormulaire = {
  siren: "",
  siret: "",
  forme_juridique: "",
  tva_intracom: "",
  capital_social: "",
  ville_rcs: "",
  pays: "",
  iban: "",
  bic: "",
  numero_declaration_activite: "",
};

// Champs affichés dans la section « Informations légales », dans cet ordre
export const CHAMPS_INFOS_LEGALES: { cle: keyof InfosLegalesFormulaire; libelle: string; exemple: string }[] = [
  { cle: "siren", libelle: "SIREN", exemple: "9 chiffres" },
  { cle: "siret", libelle: "SIRET", exemple: "14 chiffres" },
  { cle: "forme_juridique", libelle: "Forme juridique", exemple: "ex : SAS" },
  { cle: "tva_intracom", libelle: "N° de TVA intracommunautaire", exemple: "ex : FR00552032534" },
  { cle: "capital_social", libelle: "Capital social (€)", exemple: "ex : 10000" },
  { cle: "ville_rcs", libelle: "Ville du RCS", exemple: "ex : Brest" },
  { cle: "pays", libelle: "Pays (code à 2 lettres)", exemple: "FR par défaut" },
  { cle: "iban", libelle: "IBAN", exemple: "ex : FR76 3000 6000 0112 3456 7890 189" },
  { cle: "bic", libelle: "BIC", exemple: "8 ou 11 caractères" },
  { cle: "numero_declaration_activite", libelle: "N° de déclaration d'activité", exemple: "organisme de formation" },
];

export const MESSAGE_INFOS_LEGALES_REFUSEES =
  "Informations refusées par le serveur : vérifiez le SIREN, le SIRET, le n° de TVA, l'IBAN, le BIC et le pays.";

/** Valeurs du formulaire pour un organisme existant (le capital, stocké en centimes, est affiché en euros). */
export function infosLegalesDepuisOrganisme(org: Organisme): InfosLegalesFormulaire {
  return {
    siren: org.siren ?? "",
    siret: org.siret ?? "",
    forme_juridique: org.forme_juridique ?? "",
    tva_intracom: org.tva_intracom ?? "",
    capital_social: org.capital_social_cents != null ? String(org.capital_social_cents / 100) : "",
    ville_rcs: org.ville_rcs ?? "",
    pays: org.pays ?? "",
    iban: org.iban ?? "",
    bic: org.bic ?? "",
    numero_declaration_activite: org.numero_declaration_activite ?? "",
  };
}

/** Champs généraux de l'organisme, tels que l'API les attend. */
export function champsGeneraux(formData: OrganisationFormData) {
  return {
    nom: formData.nom,
    adresse: formData.adresse,
    ville: formData.ville,
    code_postal: formData.code_postal,
    contact: formData.contact,
    org_code: formData.org_code,
  };
}

/**
 * Champs légaux pour une modification : un champ vide est envoyé à null, ce qui l'efface côté serveur
 * (le pays vide est ignoré par le serveur, qui garde FR). Renvoie null si le capital est illisible.
 */
export function infosLegalesPourModification(infos: InfosLegalesFormulaire): Record<string, string | number | null> | null {
  const remplis = infosLegalesPourEnvoi(infos);
  if (!remplis) return null;
  const resultat: Record<string, string | number | null> = { ...remplis };
  for (const { cle } of CHAMPS_INFOS_LEGALES) {
    const champApi = cle === "capital_social" ? "capital_social_cents" : cle;
    if (!(champApi in resultat)) resultat[champApi] = null;
  }
  return resultat;
}

/**
 * Champs légaux à envoyer à l'API : les champs vides sont omis, le capital en euros devient des centimes.
 * Renvoie null si le capital n'est pas un montant lisible.
 */
export function infosLegalesPourEnvoi(infos: InfosLegalesFormulaire): Record<string, string | number> | null {
  const resultat: Record<string, string | number> = {};
  for (const { cle } of CHAMPS_INFOS_LEGALES) {
    if (cle === "capital_social") continue;
    const valeur = infos[cle].trim();
    if (valeur) resultat[cle] = valeur;
  }
  const capital = infos.capital_social.replace(/\s/g, "").replace(",", ".");
  if (capital) {
    const euros = Number(capital);
    if (!Number.isFinite(euros) || euros < 0) return null;
    resultat.capital_social_cents = Math.round(euros * 100);
  }
  return resultat;
}
