"use client";

import React, { useState, useEffect } from 'react';
import { User } from '@/types';
import { Card } from '@/components/ui/Card';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Button } from '@/components/ui/button';
import InviteModal from '@/components/settings/dashboard/invitemodal';
import UserUpdateForm from "@/components/settings/dashboard/userupdateform";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { useUser } from '@/components/user/UserContext';

const ActiveUsersAdmin: React.FC = () => {
  const { user: currentUser } = useUser();
  const [users, setUsers] = useState<User[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [roleFilter, setRoleFilter] = useState<string | null>(null);
  const [selectedUser, setSelectedUser] = useState<User | null>(null);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [isInviteModalOpen, setIsInviteModalOpen] = useState(false);
  const authFetch = useAuthFetch();

  useEffect(() => {
    const fetchUsers = async () => {
      try {
        // ✅ Using useAuthFetch hook - token sent via HttpOnly cookie
        // Call management endpoint with proper role-based filtering
        const result = await authFetch<User[]>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/users/management/accessible`, {
          method: 'GET',
        });
        
        if (result.success && result.data) {
          setUsers(result.data);
        } else {
          throw new Error('Network response was not ok');
        }
      } catch (err) {
        setError('Failed to fetch active users');
      } finally {
        setLoading(false);
      }
    };

    fetchUsers();
  }, [authFetch]);

  const handleRoleFilterChange = (value: string | null) => {
    setRoleFilter(value);
  };

  const filteredUsers = roleFilter
    ? users.filter(user => user.roles.includes(roleFilter))
    : users;

  const handleUpdateClick = (user: User) => {
    setSelectedUser(user);
    setIsModalOpen(true);
  };

  const handleUpdate = () => {
    // Fetch users again after update
    const fetchUsers = async () => {
      try {
        // ✅ Using useAuthFetch hook - token sent via HttpOnly cookie
        // Call management endpoint with proper role-based filtering
        const result = await authFetch<User[]>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/users/management/accessible`, {
          method: 'GET',
        });
        
        if (result.success && result.data) {
          setUsers(result.data);
        } else {
          throw new Error('Network response was not ok');
        }
      } catch (err) {
        setError('Failed to fetch active users');
      }
    };

    fetchUsers();
  };

  if (loading) {
    return <p>Loading...</p>;
  }

  if (error) {
    return <p>{error}</p>;
  }
  const canManageUser = (user: User): boolean => {
    // SuperAdmin can manage anyone
    if (currentUser?.roles?.includes('SuperAdmin')) {
      return true;
    }
    // Non-SuperAdmin cannot manage SuperAdmin users
    if (user.roles?.includes('SuperAdmin')) {
      return false;
    }
    return true;
  };

  const handleSendInvite = async (email: string) => {
    try {
      // ✅ Using useAuthFetch hook - token sent via HttpOnly cookie
      const result = await authFetch<any>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/mails/send_invite/`, {
        method: 'POST',
        body: JSON.stringify({
          email: email,
          session_name: 'Default Session',
        }),
      });
      
      if (result.success) {
        alert(`Invitation sent to: ${email}`);
        setIsInviteModalOpen(false);
      } else {
        alert(`Failed to send invitation: ${result.error}`);
      }
    } catch (error) {
      console.error('Error sending invitation:', error);
      alert('Failed to send invitation. Please try again.');
    }
  };
  const handleDeleteUser = async (userId: string, userEmail: string, role: string) => {
    // Frontend check: prevent deletion of SuperAdmin
    if (role === 'SuperAdmin') {
      alert("Impossible de supprimer un SuperAdmin.");
      return;
    }
    if (confirm("Êtes-vous sûr de vouloir supprimer cet utilisateur ?")) {
      try {
        // ✅ Using useAuthFetch hook - token sent via HttpOnly cookie
        // Call the management endpoint with proper role-based logic
        const result = await authFetch<any>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/users/management/delete/${userEmail}`, {
          method: 'DELETE',
        });

        if (!result.success) {
          alert(`Échec de la suppression de l'utilisateur : ${result.error}`);
          return;
        }

        // Met à jour l'état pour retirer l'utilisateur supprimé
        setUsers(prevUsers => prevUsers.filter(user => user._id !== userId));
        alert("Utilisateur supprimé avec succès");
      } catch (error) {
        console.error("Erreur lors de la suppression de l'utilisateur :", error);
        alert("Échec de la suppression. Veuillez réessayer.");
      }
    }
  };

  return (
    <Card className={'p-4 m-4 font-semibold dark:bg-white text-black shadow-gray-700 shadow-md dark:shadow-md dark:shadow-slate-400'}>
      <div className={'h-full w-full'}>
        <h2 className={'text-2xl mb-4 p-2 border-b-2 border-black'}>Utilisateurs Actifs</h2>

        {/* Invite Modal Button and Modal */}
        <Button onClick={() => setIsInviteModalOpen(true)} className="mb-4 w-full dark:bg-[#111827]">
          Envoyer une invitation
        </Button>
        <InviteModal
          isOpen={isInviteModalOpen}
          onClose={() => setIsInviteModalOpen(false)}  // Close Invite Modal
          onSend={handleSendInvite}  // Pass the function to handle sending
          initialEmail=""  // No specific user email, can be blank initially
        />

        {/* Role selection dropdown */}
        <Select onValueChange={handleRoleFilterChange}>
          <SelectTrigger className={"dark:text-white "}>
            <SelectValue placeholder="Sélectionner un rôle" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="SuperAdmin">SuperAdmin</SelectItem>
            <SelectItem value="Admin">Admin</SelectItem>
            <SelectItem value="Formateur">Formateur</SelectItem>
            <SelectItem value="Formé">Formé</SelectItem>
            <SelectItem value="Banni">Banni</SelectItem>
          </SelectContent>
        </Select>
        <Table className={'w-full mt-4'}>
          <TableHeader>
            <TableRow>
              <TableHead>Email</TableHead>
              <TableHead>Status</TableHead>
              <TableHead>Actions</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {filteredUsers.map(user => (
              <TableRow key={user._id}>
                <TableCell>
                  <div className="flex items-center">
                    <span
                      className={`h-3 w-3 rounded-full mr-2 ${user.is_active ? 'bg-green-500' : 'bg-red-500'}`}
                      title={user.is_active ? 'En ligne' : 'Hors ligne'}
                    />
                    {user.email}
                  </div>
                </TableCell>
                <TableCell>{user.is_active ? 'En ligne' : 'Hors ligne'}</TableCell>
                <TableCell>
                  {canManageUser(user) ? (
                    <>
                      <Button onClick={() => handleUpdateClick(user)}>
                        Modifier
                      </Button>
                      <Button onClick={() => handleDeleteUser(user._id, user.email, user.roles[0])} className="bg-red-500 text-white p-2 m-2">
                        Supprimer
                      </Button>
                    </>
                  ) : (
                    <span className="text-gray-500 text-sm">Cannot manage SuperAdmin</span>
                  )}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
      {selectedUser && (
        <UserUpdateForm
          isOpen={isModalOpen}
          onClose={() => setIsModalOpen(false)}
          user={selectedUser}
          onUpdate={handleUpdate}
          currentUserRole={currentUser?.roles}
        />
      )}
    </Card>
  );
};

export default ActiveUsersAdmin;