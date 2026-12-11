"use client";

import React from "react";
import { Button } from "@/components/ui/button";
import { FormateurApi } from "@/lib/types-api";
import { FormulaireCreation, OptionModele } from "./types";

interface Props {
  formulaire: FormulaireCreation;
  setFormulaire: (formulaire: FormulaireCreation) => void;
  formateurs: FormateurApi[];
  groupes: { id: string; name: string }[];
  // Modèles actifs autorisés pour l'organisme ; seuls ceux-là sont proposés
  modelesAutorises: OptionModele[];
  chargementModeles: boolean;
  modelesChoisis: string[];
  setModelesChoisis: (modeles: string[]) => void;
  onSubmit: (e: React.FormEvent) => void;
}

// Formulaire du panneau « Créer une nouvelle Session » ; l'état et l'envoi restent dans la page
const FormulaireCreationSession: React.FC<Props> = ({
  formulaire,
  setFormulaire,
  formateurs,
  groupes,
  modelesAutorises,
  chargementModeles,
  modelesChoisis,
  setModelesChoisis,
  onSubmit,
}) => (
  <form onSubmit={onSubmit} className="space-y-4 mt-6">
    <div>
      <label htmlFor="session-nom" className="block font-semibold mb-2">Nom de la Session *</label>
      <input
        id="session-nom"
        type="text"
        value={formulaire.session_name}
        onChange={(e) => setFormulaire({ ...formulaire, session_name: e.target.value })}
        className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
        required
      />
    </div>

    <div>
      <label htmlFor="session-description" className="block font-semibold mb-2">Description (optionnel)</label>
      <textarea
        id="session-description"
        value={formulaire.description}
        onChange={(e) => setFormulaire({ ...formulaire, description: e.target.value })}
        className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
        rows={3}
      />
    </div>

    <div>
      <label htmlFor="session-formateur" className="block font-semibold mb-2">Formateur *</label>
      <select
        id="session-formateur"
        value={formulaire.formateur_id}
        onChange={(e) => setFormulaire({ ...formulaire, formateur_id: e.target.value })}
        className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
        required
      >
        <option value="">Sélectionnez un formateur</option>
        {formateurs.map((f) => (
          <option key={f.id} value={f.id}>
            {f.prenom && f.nom ? `${f.prenom} ${f.nom}${f.matricule ? ` (${f.matricule})` : ''}` : f.email}
          </option>
        ))}
      </select>
    </div>

    <div>
      <label htmlFor="session-groupe" className="block font-semibold mb-2">Groupe *</label>
      <select
        id="session-groupe"
        value={formulaire.group_id}
        onChange={(e) => setFormulaire({ ...formulaire, group_id: e.target.value })}
        className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
        required
      >
        <option value="">Sélectionnez un groupe</option>
        {groupes.map((g) => (
          <option key={g.id} value={g.id}>
            {g.name}
          </option>
        ))}
      </select>
    </div>

    <div>
      <label htmlFor="session-debut" className="block font-semibold mb-2">Date et heure de début *</label>
      <input
        id="session-debut"
        type="datetime-local"
        value={formulaire.start_time}
        onChange={(e) => setFormulaire({ ...formulaire, start_time: e.target.value })}
        className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
        required
      />
    </div>

    <div>
      <label htmlFor="session-fin" className="block font-semibold mb-2">Date et heure de fin *</label>
      <input
        id="session-fin"
        type="datetime-local"
        value={formulaire.end_time}
        onChange={(e) => setFormulaire({ ...formulaire, end_time: e.target.value })}
        className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
        required
      />
    </div>

    <div>
      <label className="block font-semibold mb-2">Modèles IA</label>
      {chargementModeles ? (
        <p className="text-gray-500 text-sm">Chargement des modèles IA disponibles...</p>
      ) : modelesAutorises.length === 0 ? (
        <p className="text-gray-500 text-sm">Aucun modèle IA autorisé pour cet organisme</p>
      ) : (
        <div className="border rounded px-3 py-2 space-y-2 max-h-48 overflow-y-auto bg-white text-black">
          {modelesAutorises.map((model) => (
            <div key={model.id} className="flex items-center">
              <input
                type="checkbox"
                id={`model-create-${model.id}`}
                checked={modelesChoisis.includes(model.id)}
                onChange={(e) => {
                  if (e.target.checked) {
                    setModelesChoisis([...modelesChoisis, model.id]);
                  } else {
                    setModelesChoisis(modelesChoisis.filter((m) => m !== model.id));
                  }
                }}
                className="mr-2"
              />
              <label htmlFor={`model-create-${model.id}`} className="text-sm cursor-pointer">
                {model.name}
              </label>
            </div>
          ))}
        </div>
      )}
    </div>

    <p className="text-sm text-gray-600 p-2 border-l-2 border-blue-500">
      Note : L&apos;allocation des modèles IA est définie au moment de la création et ne peut pas être modifiée ultérieurement.
    </p>

    <Button type="submit" className="w-full bg-blue-600 text-white hover:bg-blue-700">
      Créer la Session
    </Button>
  </form>
);

export default FormulaireCreationSession;
