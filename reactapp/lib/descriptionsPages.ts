/**
 * Descriptions courtes des pages, affichées dans les bulles d'aide « ? » du menu latéral et de l'accueil
 */

// Pas une page : l'entrée ouvre la fenêtre de téléchargement des requêtes
export const TELECHARGER = "telecharger";

export const DESCRIPTIONS_PAGES: Record<string, string> = {
    "/dashboard": "Retrouvez la présentation de la plateforme et vos raccourcis.",
    "/conversation": "Dialoguez avec un modèle de texte et comparez les réponses de plusieurs modèles.",
    "/imagegenerator": "Générez des images à partir d'une description.",
    "/videogenerator": "Générez des vidéos à partir d'une description.",
    "/sessions": "Créez et suivez les sessions : groupe, formateur, dates et modèles autorisés.",
    "/groups": "Organisez vos formés en groupes et gérez leurs membres.",
    "/users": "Consultez et gérez les comptes de votre périmètre.",
    "/organizations": "Créez et configurez les organismes et leurs administrateurs.",
    "/models": "Configurez les modèles d'IA et leur disponibilité.",
    "/usage": "Suivez l'utilisation des modèles et les coûts associés.",
    "/budgets": "Définissez les plafonds de consommation et consultez les tarifs.",
    "/facturation": "Consultez les factures et les avoirs, et téléchargez leur PDF.",
    "/documentations": "Documentation officielle des technologies de la plateforme, pour les développeurs.",
    "/support": "Donnez votre avis sur la plateforme.",
    [TELECHARGER]: "Téléchargez l'historique de vos requêtes au format PDF.",
};
