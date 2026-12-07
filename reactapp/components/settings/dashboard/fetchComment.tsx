"use client";

import React, { useEffect, useState } from 'react';
import { CommentModelDisplay } from '@/types';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { useUser } from '@/components/user/UserContext';
import { formaterDateHeure } from '@/lib/utils';

interface FetchCommentsProps {
  refreshTrigger?: number; // À incrémenter pour déclencher un rechargement
}

const FetchComments: React.FC<FetchCommentsProps> = ({ refreshTrigger = 0 }) => {
  const [comments, setComments] = useState<CommentModelDisplay[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<{ rating?: number; user_email?: string }>({});
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('asc');
  const authFetch = useAuthFetch();
  const { user: currentUser } = useUser();
  const estSuperAdmin = currentUser?.roles?.includes("SuperAdmin") ?? false;
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  // Le filtrage et le tri se font dans le navigateur : inutile de recharger les commentaires à chaque
  // changement de filtre
  useEffect(() => {
    const chargerCommentaires = async () => {
      try {
        // Utilise la méthode GET (c'était à tort un POST auparavant)
        const result = await authFetch<CommentModelDisplay[]>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/comments/`,
          { method: 'GET' }
        );

        if (result.success && result.data) {
          setComments(result.data);
          setError(null);
        } else {
          throw new Error('Échec du chargement des commentaires');
        }
      } catch (err) {
        const errorMsg = err instanceof Error ? err.message : 'Échec du chargement des commentaires';
        setError(errorMsg);
        setComments([]);
      } finally {
        setLoading(false);
      }
    };

    chargerCommentaires();
  }, [authFetch, refreshTrigger]);

  const gererChangementFiltreNote = (e: React.ChangeEvent<HTMLSelectElement>) => {
    setFilter({
      ...filter,
      rating: e.target.value ? parseInt(e.target.value, 10) : undefined,
    });
  };

  const gererChangementFiltreMail = (e: React.ChangeEvent<HTMLInputElement>) => {
    setFilter({
      ...filter,
      user_email: e.target.value || undefined,
    });
  };

  const gererChangementOrdreTri = () => {
    setSortOrder((prevOrder) => (prevOrder === 'asc' ? 'desc' : 'asc'));
  };

  // Suppression réservée au SuperAdmin (la route du back le refuse aux autres rôles)
  const gererSuppression = async (comment: CommentModelDisplay) => {
    const id = comment._id;
    if (!id) {
      return;
    }
    if (!window.confirm(`Êtes-vous sûr de vouloir supprimer le commentaire « ${comment.titre} » ? Cette action est définitive.`)) {
      return;
    }
    setDeletingId(id);
    setActionError(null);
    try {
      const result = await authFetch(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/comments/${id}`,
        { method: 'DELETE' }
      );
      if (result.success) {
        setComments((previous) => previous.filter((item) => item._id !== id));
      } else {
        setActionError(result.error || 'Échec de la suppression du commentaire');
      }
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Échec de la suppression du commentaire');
    } finally {
      setDeletingId(null);
    }
  };

  const sortedComments = [...comments].sort((a, b) => {
    if (sortOrder === 'asc') {
      return a.rating - b.rating;
    } else {
      return b.rating - a.rating;
    }
  });

  const filteredComments = sortedComments.filter((comment) => {
    return (
      (!filter.rating || comment.rating === filter.rating) &&
      (!filter.user_email || comment.user_email.includes(filter.user_email))
    );
  });

  if (loading) {
    return <p>Chargement...</p>;
  }

  if (error) {
    return <p>{error}</p>;
  }

  return (
    <div>
      <div className="flex space-x-4 mb-4">
        <select
          name="rating"
          value={filter.rating || ''}
          onChange={gererChangementFiltreNote}
          className="border p-2 rounded"
        >
          <option value="">Toutes les notes</option>
          {[1, 2, 3, 4, 5].map((rating) => (
            <option key={rating} value={rating}>
              {rating}
            </option>
          ))}
        </select>
        <input
          type="text"
          placeholder="Filtrer par email"
          value={filter.user_email || ''}
          onChange={gererChangementFiltreMail}
          className="border p-2 rounded"
        />
        <button onClick={gererChangementOrdreTri} className="border p-2 rounded">
          Trier par note ({sortOrder === 'asc' ? 'croissante' : 'décroissante'})
        </button>
      </div>
      {actionError && <p className="mb-2 text-red-600">{actionError}</p>}
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Date</TableHead>
            <TableHead>Titre</TableHead>
            <TableHead>Note</TableHead>
            <TableHead>Email</TableHead>
            <TableHead>Commentaire</TableHead>
            {estSuperAdmin && <TableHead>Actions</TableHead>}
          </TableRow>
        </TableHeader>
        <TableBody>
          {filteredComments.map((comment) => (
            <TableRow key={comment._id}>
              <TableCell>{comment.created_at ? formaterDateHeure(comment.created_at) : '—'}</TableCell>
              <TableCell>{comment.titre}</TableCell>
              <TableCell>{comment.rating}/5</TableCell>
              <TableCell>{comment.user_email}</TableCell>
              <TableCell>{comment.contenu}</TableCell>
              {estSuperAdmin && (
                <TableCell>
                  <button
                    onClick={() => gererSuppression(comment)}
                    disabled={deletingId === comment._id}
                    className="border p-2 rounded text-red-600 disabled:opacity-50"
                  >
                    {deletingId === comment._id ? 'Suppression…' : 'Supprimer'}
                  </button>
                </TableCell>
              )}
            </TableRow>
          ))}
          {filteredComments.length === 0 && (
            <TableRow>
              <TableCell colSpan={estSuperAdmin ? 6 : 5} className="text-center text-gray-500">
                {comments.length === 0 ? 'Aucun commentaire pour le moment.' : 'Aucun commentaire ne correspond aux filtres.'}
              </TableCell>
            </TableRow>
          )}
        </TableBody>
      </Table>
    </div>
  );
};

export default FetchComments;
