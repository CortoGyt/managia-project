"use client";

import React from "react";
import { Button } from "@/components/ui/button";
import { FormulaireEdition } from "./types";

interface Props {
  formulaire: FormulaireEdition;
  setFormulaire: (formulaire: FormulaireEdition) => void;
  onSubmit: (e: React.FormEvent) => void;
}

// Formulaire du panneau « Modifier la Session » : seuls la description, les dates et le statut sont modifiables
const FormulaireEditionSession: React.FC<Props> = ({ formulaire, setFormulaire, onSubmit }) => (
  <form onSubmit={onSubmit} className="space-y-4 mt-6">
    <div>
      <label htmlFor="edition-description" className="block font-semibold mb-2">Description</label>
      <textarea
        id="edition-description"
        value={formulaire.description}
        onChange={(e) => setFormulaire({ ...formulaire, description: e.target.value })}
        className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
        rows={3}
      />
    </div>

    <div>
      <label htmlFor="edition-debut" className="block font-semibold mb-2">Date et heure de début *</label>
      <input
        id="edition-debut"
        type="datetime-local"
        value={formulaire.start_time}
        onChange={(e) => setFormulaire({ ...formulaire, start_time: e.target.value })}
        className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
        required
      />
    </div>

    <div>
      <label htmlFor="edition-fin" className="block font-semibold mb-2">Date et heure de fin *</label>
      <input
        id="edition-fin"
        type="datetime-local"
        value={formulaire.end_time}
        onChange={(e) => setFormulaire({ ...formulaire, end_time: e.target.value })}
        className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
        required
      />
    </div>

    <div>
      <label htmlFor="edition-statut" className="block font-semibold mb-2">Statut</label>
      <select
        id="edition-statut"
        value={formulaire.status}
        onChange={(e) => setFormulaire({ ...formulaire, status: e.target.value })}
        className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
      >
        <option value="En cours">En cours</option>
        <option value="Terminé">Terminé</option>
      </select>
    </div>

    <p className="text-sm text-gray-600 p-2 border-l-2 border-gray-400">
      Note : Les champs nom de la session, groupe, formateur et organisme ne peuvent pas être modifiés.
    </p>

    <Button type="submit" className="w-full bg-blue-600 text-white hover:bg-blue-700">
      Mettre à jour la Session
    </Button>
  </form>
);

export default FormulaireEditionSession;
