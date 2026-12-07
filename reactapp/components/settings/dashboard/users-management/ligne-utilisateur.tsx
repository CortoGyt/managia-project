"use client";

import React from "react";
import { CheckCircle, Edit2, KeyRound, Save, Trash2, X } from "lucide-react";
import { Input } from "@/components/ui/input";
import { User } from "@/types";
import { libelleRole } from "@/lib/roles";
import SelectRole from "./select-role";
import RechercheGroupe from "./recherche-groupe";
import { FormulaireUtilisateur, Group, MajFormulaire } from "./types";

// Ce que le tableau transmet à chaque ligne : état de l'édition en cours et actions du parent
export interface PropsCommunesLigne {
  editingId: string | null;
  formData: FormulaireUtilisateur;
  setFormData: MajFormulaire;
  groupes: Group[];
  // En édition : groupes dont l'utilisateur est membre et qu'on va retirer (case décochée)
  groupesARetirer: Set<string>;
  setGroupesARetirer: (groupes: Set<string>) => void;
  estSuperAdmin: boolean;
  emailCourant: string;
  onModifier: (user: User) => void;
  onEnregistrer: (email: string) => void;
  onAnnuler: () => void;
  onReinitialiserMotDePasse: (email: string) => void;
  onSupprimer: (email: string) => void;
}

interface LigneUtilisateurProps extends PropsCommunesLigne {
  user: User;
}

const LigneUtilisateur: React.FC<LigneUtilisateurProps> = ({
  user,
  editingId,
  formData,
  setFormData,
  groupes,
  groupesARetirer,
  setGroupesARetirer,
  estSuperAdmin,
  emailCourant,
  onModifier,
  onEnregistrer,
  onAnnuler,
  onReinitialiserMotDePasse,
  onSupprimer,
}) => {
  const enEdition = editingId === user.email;

  return (
    <tr className="border-b hover:bg-gray-50 dark:hover:bg-gray-800">
      <td className="px-6 py-4">
        {enEdition ? (
          <Input type="email" value={formData.email} disabled className="dark:bg-gray-700 dark:border-gray-600 dark:text-white" />
        ) : (
          <p className="text-sm font-medium">{user.email}</p>
        )}
      </td>

      <td className="px-6 py-4">
        <p className="text-sm">{user.matricule || "-"}</p>
      </td>

      <td className="px-6 py-4">
        {enEdition ? (
          <SelectRole
            valeur={formData.roles[0]}
            estSuperAdmin={estSuperAdmin}
            onChange={(value) => setFormData({ ...formData, roles: [value] })}
          />
        ) : (
          <div className="flex flex-wrap gap-1">
            {user.roles?.map((role) => (
              <span key={role} className="inline-block px-2 py-1 text-xs bg-blue-100 dark:bg-blue-900 text-blue-800 dark:text-blue-200 rounded">
                {libelleRole(role)}
              </span>
            ))}
          </div>
        )}
      </td>

      <td className="px-6 py-4">
        <p className="text-sm">{user.organism_name || "-"}</p>
      </td>

      <td className="px-6 py-4">
        {enEdition ? (
          <div className="flex flex-col gap-2 min-w-[180px]">
            {/* Groupes actuels : décocher = retirer de ce groupe à l'enregistrement */}
            {(user.group_ids && user.group_ids.length > 0) && (
              <div className="flex flex-col gap-1">
                {user.group_ids.map((groupId, idx) => (
                  <label key={groupId} className="flex items-center gap-2 text-sm cursor-pointer">
                    <input
                      type="checkbox"
                      checked={!groupesARetirer.has(groupId)}
                      onChange={(e) => {
                        const suivant = new Set(groupesARetirer);
                        if (e.target.checked) {
                          suivant.delete(groupId);
                        } else {
                          suivant.add(groupId);
                        }
                        setGroupesARetirer(suivant);
                      }}
                      className="w-4 h-4"
                    />
                    <span>{user.group_names?.[idx] || groupId}</span>
                  </label>
                ))}
              </div>
            )}

            {/* Ajout à un nouveau groupe (groupes déjà rejoints exclus des suggestions) */}
            <RechercheGroupe
              variante="edition"
              groupes={groupes}
              exclus={user.group_ids || []}
              groupeChoisi={formData.group_id}
              onChoisir={(groupId) => setFormData({ ...formData, group_id: groupId })}
            />
          </div>
        ) : (
          <>
            {user.group_names && user.group_names.length > 0 ? (
              <div className="flex flex-wrap gap-1">
                {user.group_names.map((group, index) => (
                  <span key={`${group}-${index}`} className="inline-block px-2 py-1 text-xs bg-purple-100 dark:bg-purple-900 text-purple-800 dark:text-purple-200 rounded">
                    {group}
                  </span>
                ))}
              </div>
            ) : (
              <p className="text-sm text-gray-500">-</p>
            )}
          </>
        )}
      </td>

      <td className="px-6 py-4">
        {enEdition ? (
          <label className="flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={formData.is_active}
              onChange={(e) => setFormData({ ...formData, is_active: e.target.checked })}
              className="w-4 h-4"
            />
            <span className="text-sm">Actif</span>
          </label>
        ) : (
          <div className="flex items-center gap-2">
            {user.is_active ? (
              <>
                <CheckCircle className="w-4 h-4 text-green-500" />
                <span className="text-sm">Actif</span>
              </>
            ) : (
              <span className="text-sm text-gray-500">Inactif</span>
            )}
          </div>
        )}
      </td>

      <td className="px-6 py-4">
        <div className="flex gap-2">
          {enEdition ? (
            <>
              <button onClick={() => onEnregistrer(user.email)} className="p-2 hover:bg-green-100 dark:hover:bg-green-900/30 rounded" title="Enregistrer les modifications">
                <Save className="w-4 h-4 text-green-500" />
              </button>
              <button onClick={onAnnuler} className="p-2 hover:bg-gray-200 dark:hover:bg-gray-700 rounded" title="Annuler">
                <X className="w-4 h-4 text-gray-500" />
              </button>
            </>
          ) : user.can_manage === false ? (
            <span className="text-xs text-gray-400 italic" title="Vous n'êtes pas membre d'un groupe commun avec cet utilisateur">
              Lecture seule
            </span>
          ) : (
            <>
              <button onClick={() => onModifier(user)} className="p-2 hover:bg-blue-100 dark:hover:bg-blue-900/30 rounded" title="Modifier l'utilisateur">
                <Edit2 className="w-4 h-4 text-blue-500" />
              </button>
              {user.email !== emailCourant && (
                <button onClick={() => onReinitialiserMotDePasse(user.email)} className="p-2 hover:bg-amber-100 dark:hover:bg-amber-900/30 rounded" title="Envoyer un lien de réinitialisation du mot de passe">
                  <KeyRound className="w-4 h-4 text-amber-500" />
                </button>
              )}
              {user.email !== emailCourant && (
                <button onClick={() => onSupprimer(user.email)} className="p-2 hover:bg-red-100 dark:hover:bg-red-900/30 rounded" title="Supprimer l'utilisateur">
                  <Trash2 className="w-4 h-4 text-red-500" />
                </button>
              )}
            </>
          )}
        </div>
      </td>
    </tr>
  );
};

export default LigneUtilisateur;
