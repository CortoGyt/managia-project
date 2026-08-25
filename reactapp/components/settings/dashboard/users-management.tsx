"use client";

import React, { useState, useEffect, useCallback } from "react";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { useUser } from "@/components/user/UserContext";
import { Users, Plus, Edit2, Trash2, X, CheckCircle, Save } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { User } from "@/types";
import UserImportCSV from "@/components/settings/dashboard/user_import_csv";

interface Organisme {
  _id: string;
  nom: string;
  ville?: string;
}

interface Group {
  id: string;
  name: string;
  organism_id?: string;
}

const UsersManagementContent: React.FC = () => {
  const { user: currentUser } = useUser();
  const authFetch = useAuthFetch();

  const [users, setUsers] = useState<User[]>([]);
  const [organismes, setOrganismes] = useState<Organisme[]>([]);
  const [groups, setGroups] = useState<Group[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isLoadingOrganismes, setIsLoadingOrganismes] = useState(false);
  const [isLoadingGroups, setIsLoadingGroups] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [isCreating, setIsCreating] = useState(false);
  const [showImportCSV, setShowImportCSV] = useState(false);
  const [groupSearch, setGroupSearch] = useState("");
  const [showGroupSuggestions, setShowGroupSuggestions] = useState(false);
  const [userSearch, setUserSearch] = useState("");

  const [formData, setFormData] = useState({
    email: "",
    nom: "",
    prenom: "",
    roles: ["Formé"],
    is_active: true,
    organism_id: "",
    group_id: "",
  });

  const fetchUsers = useCallback(async () => {
    try {
      setIsLoading(true);
      const result = await authFetch<User[]>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/users/management/accessible`
      );

      if (result.success && result.data) {
        setUsers(result.data);
        setError(null);
      } else {
        setError(result.error || "Failed to fetch users");
      }
    } catch (err: any) {
      setError(err.message || "Error fetching users");
    } finally {
      setIsLoading(false);
    }
  }, [authFetch]);

  const fetchOrganismes = useCallback(async () => {
    try {
      setIsLoadingOrganismes(true);
      const result = await authFetch<Organisme[]>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/`
      );

      if (result.success && result.data) {
        setOrganismes(result.data);
      } else {
        setOrganismes([]);
      }
    } catch {
      setOrganismes([]);
    } finally {
      setIsLoadingOrganismes(false);
    }
  }, [authFetch]);

  const fetchGroups = useCallback(async (organizeId?: string) => {
    try {
      setIsLoadingGroups(true);
      const endpoint = organizeId
        ? `${process.env.NEXT_PUBLIC_API_BASE_URL}/groups/all?organism_id=${organizeId}`
        : `${process.env.NEXT_PUBLIC_API_BASE_URL}/groups/all`;

      const result = await authFetch<any[]>(endpoint);

      if (result.success && result.data) {
        const groupList: Group[] = result.data.map((g: any) => ({
          id: g.id || g._id,
          name: g.name || g.nom_identifiant || g.id,
          organism_id: g.organism_id,
        }));
        setGroups(groupList);
      } else {
        setGroups([]);
      }
    } catch {
      setGroups([]);
    } finally {
      setIsLoadingGroups(false);
    }
  }, [authFetch]);

  useEffect(() => {
    fetchUsers();
  }, [fetchUsers]);

  useEffect(() => {
    if (currentUser?.roles?.[0] === "SuperAdmin") {
      fetchOrganismes();
    }
  }, [currentUser, fetchOrganismes]);

  useEffect(() => {
    // Fetch groups when organization changes or when creating
    if (formData.organism_id) {
      fetchGroups(formData.organism_id);
    } else if (!formData.organism_id && currentUser?.organism_id) {
      fetchGroups(currentUser.organism_id);
    } else {
      fetchGroups();
    }
  }, [formData.organism_id, isCreating, fetchGroups]);

  useEffect(() => {
    if (!isCreating) return;
    if (currentUser?.roles?.[0] !== "SuperAdmin" && currentUser?.organism_id) {
      setFormData((previous) => ({ ...previous, organism_id: currentUser.organism_id || "" }));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isCreating, currentUser]);

  const handleCreateUser = async () => {
    const selectedRole = formData.roles[0];
    const isSuperAdminCreation = selectedRole === "SuperAdmin";

    if (!formData.email) {
      alert("Email is required");
      return;
    }

    if (!formData.nom || !formData.nom.trim()) {
      alert("Nom (last name) is required");
      return;
    }

    if (!formData.prenom || !formData.prenom.trim()) {
      alert("Prénom (first name) is required");
      return;
    }

    if (!isSuperAdminCreation && !formData.organism_id) {
      alert("Organization is required for this role");
      return;
    }

    try {
      const createUrl = isSuperAdminCreation
        ? `${process.env.NEXT_PUBLIC_API_BASE_URL}/users/register`
        : `${process.env.NEXT_PUBLIC_API_BASE_URL}/users/management/create`;

      const result = await authFetch<User>(
        createUrl,
        {
          method: "POST",
          body: JSON.stringify({
            email: formData.email,
            nom: formData.nom.trim(),
            prenom: formData.prenom.trim(),
            roles: formData.roles,
            is_active: formData.is_active,
            organism_id: isSuperAdminCreation ? null : formData.organism_id,
            group_id: formData.group_id || null,
          }),
        }
      );

      if (result.success && result.data) {
        setUsers([...users, result.data]);
        resetForm();
      } else {
        alert(result.error || "Failed to create user");
      }
    } catch (err: any) {
      alert(err.message || "Error creating user");
    }
  };

  const handleUpdateUser = async (email: string) => {
    const user = users.find((u) => u.email === email);
    if (!user) return;

    try {
      const result = await authFetch<User>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/users/management/update/${email}`,
        {
          method: "PUT",
          body: JSON.stringify({
            roles: formData.roles,
            is_active: formData.is_active,
            group_id: formData.group_id || null,
          }),
        }
      );

      if (result.success && result.data) {
        const updatedUser = result.data;
        setUsers(users.map((u) => (u.email === email ? updatedUser : u)));
        setEditingId(null);
        resetForm();
      } else {
        alert(result.error || "Failed to update user");
      }
    } catch (err: any) {
      alert(err.message || "Error updating user");
    }
  };

  const handleDeleteUser = async (email: string) => {
    if (!confirm(`Are you sure you want to delete ${email}?`)) return;

    try {
      const result = await authFetch<{ success: boolean }>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/users/management/delete/${email}`,
        { method: "DELETE" }
      );

      if (result.success) {
        setUsers(users.filter((u) => u.email !== email));
      } else {
        alert(result.error || "Failed to delete user");
      }
    } catch (err: any) {
      alert(err.message || "Error deleting user");
    }
  };

  const resetForm = () => {
    setFormData({
      email: "",
      nom: "",
      prenom: "",
      roles: ["Formé"],
      is_active: true,
      organism_id: "",
      group_id: "",
    });
    setGroupSearch("");
    setShowGroupSuggestions(false);
    setEditingId(null);
    setIsCreating(false);
  };

  const startEdit = (user: User) => {
    setEditingId(user.email);
    // Only initialize fields that are editable in update mode: roles, is_active, group_id
    // nom, prenom, organism_id are immutable and are not rendered in table edit form
    setFormData({
      email: user.email,  // Rendered as disabled input for context
      nom: "",  // Not rendered in edit mode
      prenom: "",  // Not rendered in edit mode
      roles: user.roles || ["Formé"],  // Editable
      is_active: user.is_active,  // Editable
      organism_id: "",  // Not rendered in edit mode (shown as read-only text user.organism_name)
      group_id: user.group_id || "",  // Editable
    });
    setGroupSearch("");
    setShowGroupSuggestions(false);
  };

  const startCreate = () => {
    resetForm();
    setIsCreating(true);
  };

  if (!currentUser || !["SuperAdmin", "Admin", "Formateur"].includes(currentUser.roles?.[0])) {
    return null;
  }

  return (
    <div>
      <div className="flex items-center gap-3 p-4 bg-blue-500/10 rounded-lg mb-6">
        <Users className="w-6 h-6 text-blue-500" />
        <div>
          <h2 className="text-lg font-bold">User Management</h2>
          <p className="text-sm text-muted-foreground">Manage users based on your role and organization</p>
        </div>
      </div>

      {/* Import CSV Section Toggle */}
      <div className="mb-6 flex gap-3 flex-wrap">
        {!showImportCSV && (
          <Button
            onClick={() => {
              setShowImportCSV(true);
              resetForm();
            }}
            className="bg-green-500 hover:bg-green-600 text-white"
          >
            Import CSV
          </Button>
        )}
        {showImportCSV && (
          <Button
            onClick={() => setShowImportCSV(false)}
            variant="outline"
            className="dark:bg-gray-700 dark:border-gray-600 dark:text-white"
          >
            Back to User Management
          </Button>
        )}
      </div>

      {showImportCSV && (
        <Card className="p-6 mb-8 bg-gradient-to-br from-green-50 to-blue-50 dark:from-green-900/20 dark:to-blue-900/20 border-green-200 dark:border-green-700">
          <h2 className="text-2xl font-bold mb-4">Import Users from CSV</h2>
          <UserImportCSV
            organism_id={currentUser?.organism_id}
            onImportComplete={() => {
            fetchUsers();
            setShowImportCSV(false);
          }} />
        </Card>
      )}

      {!showImportCSV && isCreating && (
        <Card className="p-6 mb-8 bg-blue-50 dark:bg-blue-900/20 border-blue-200">
          <div className="flex justify-between items-center mb-4">
            <h3 className="text-lg font-semibold">Create New User</h3>
            <button onClick={resetForm} className="p-1 hover:bg-gray-200 dark:hover:bg-gray-700 rounded">
              <X className="w-5 h-5" />
            </button>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
            <div>
              <label className="block text-sm font-medium mb-2">Email</label>
              <Input
                type="email"
                placeholder="user@example.com"
                value={formData.email}
                onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                className="dark:bg-gray-700 dark:border-gray-600 dark:text-white"
              />
            </div>

            <div>
              <label className="block text-sm font-medium mb-2">Nom (Last Name) <span className="text-red-500">*</span></label>
              <Input
                type="text"
                placeholder="Surname"
                value={formData.nom}
                onChange={(e) => setFormData({ ...formData, nom: e.target.value })}
                className="dark:bg-gray-700 dark:border-gray-600 dark:text-white"
              />
            </div>

            <div>
              <label className="block text-sm font-medium mb-2">Prénom (First Name) <span className="text-red-500">*</span></label>
              <Input
                type="text"
                placeholder="Given name"
                value={formData.prenom}
                onChange={(e) => setFormData({ ...formData, prenom: e.target.value })}
                className="dark:bg-gray-700 dark:border-gray-600 dark:text-white"
              />
            </div>

            <div>
              <label className="block text-sm font-medium mb-2">Role</label>
              <Select
                value={formData.roles[0]}
                onValueChange={(value) =>
                  setFormData({
                    ...formData,
                    roles: [value],
                    organism_id:
                      value === "SuperAdmin"
                        ? ""
                        : currentUser?.roles?.[0] !== "SuperAdmin"
                          ? currentUser?.organism_id || formData.organism_id
                          : formData.organism_id,
                    group_id: ["Formateur", "Formé"].includes(value) ? formData.group_id : "",
                  })
                }
              >
                <SelectTrigger className="dark:bg-gray-700 dark:border-gray-600 dark:text-white">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="Formé">Student</SelectItem>
                  <SelectItem value="Formateur">Formateur</SelectItem>
                  {currentUser.roles?.[0] === "SuperAdmin" && (
                    <>
                      <SelectItem value="Admin">Admin</SelectItem>
                      <SelectItem value="SuperAdmin">SuperAdmin</SelectItem>
                    </>
                  )}
                </SelectContent>
              </Select>
            </div>

            <div>
              <label className="block text-sm font-medium mb-2">Organization</label>
              {currentUser.roles?.[0] === "SuperAdmin" ? (
                <Select
                  value={formData.organism_id}
                  onValueChange={(value) => setFormData({ ...formData, organism_id: value })}
                >
                  <SelectTrigger className="dark:bg-gray-700 dark:border-gray-600 dark:text-white">
                    <SelectValue placeholder={isLoadingOrganismes ? "Loading organisations..." : "Select an organisation"} />
                  </SelectTrigger>
                  <SelectContent>
                    {organismes.map((org) => (
                      <SelectItem key={org._id} value={org._id}>
                        {org.nom}
                        {org.ville ? ` - ${org.ville}` : ""}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              ) : (
                <Input
                  value={currentUser.organism_id || "No organisation available"}
                  disabled
                  className="dark:bg-gray-700 dark:border-gray-600 dark:text-white"
                />
              )}
              {currentUser.roles?.[0] === "SuperAdmin" && !isLoadingOrganismes && organismes.length === 0 && (
                <p className="text-xs text-amber-600 dark:text-amber-400 mt-2">No organisations found. Create one first.</p>
              )}
            </div>

            {["Formateur", "Formé"].includes(formData.roles[0]) && (
              <div className="relative">
                <label className="block text-sm font-medium mb-2">Group (optional)</label>
                <div className="relative">
                  <Input
                    placeholder="Type group name..."
                    value={groupSearch}
                    onChange={(e) => {
                      setGroupSearch(e.target.value);
                      setShowGroupSuggestions(true);
                    }}
                    onFocus={() => setShowGroupSuggestions(true)}
                    className="dark:bg-gray-700 dark:border-gray-600 dark:text-white"
                  />
                  {showGroupSuggestions && groupSearch && (
                    <div className="absolute top-full left-0 right-0 mt-1 bg-white dark:bg-gray-700 border border-gray-300 dark:border-gray-600 rounded shadow-lg max-h-48 overflow-y-auto z-10">
                      {groups
                        .filter((g) => g.name.toLowerCase().includes(groupSearch.toLowerCase()))
                        .map((group) => (
                          <div
                            key={group.id}
                            onClick={() => {
                              setFormData({ ...formData, group_id: group.id });
                              setGroupSearch(group.name);
                              setShowGroupSuggestions(false);
                            }}
                            className="px-4 py-2 hover:bg-blue-50 dark:hover:bg-blue-900/30 cursor-pointer text-sm"
                          >
                            {group.name}
                          </div>
                        ))}
                      {groups.filter((g) => g.name.toLowerCase().includes(groupSearch.toLowerCase())).length === 0 && (
                        <div className="px-4 py-2 text-sm text-gray-500 dark:text-gray-400">No groups found</div>
                      )}
                    </div>
                  )}
                  {formData.group_id && !groupSearch && (
                    <div className="text-xs text-green-600 dark:text-green-400 mt-1">
                      ✓ Group selected: {groups.find((g) => g.id === formData.group_id)?.name || formData.group_id}
                    </div>
                  )}
                </div>
              </div>
            )}

            <div className="flex items-center gap-2 mt-6">
              <input
                type="checkbox"
                checked={formData.is_active}
                onChange={(e) => setFormData({ ...formData, is_active: e.target.checked })}
                className="w-4 h-4"
              />
              <label className="text-sm font-medium">Active</label>
            </div>
          </div>

          <div className="flex gap-2 justify-end">
            <Button variant="outline" onClick={resetForm} className="dark:bg-gray-700 dark:border-gray-600 dark:text-white">
              Cancel
            </Button>
            <Button onClick={handleCreateUser} className="bg-blue-500 hover:bg-blue-600 text-white">
              <Plus className="w-4 h-4 mr-2" />
              Create User
            </Button>
          </div>
        </Card>
      )}

      {!showImportCSV && !isCreating && (
        <div className="mb-6">
          <Button onClick={startCreate} className="bg-blue-500 hover:bg-blue-600 text-white">
            <Plus className="w-4 h-4 mr-2" />
            New User
          </Button>
        </div>
      )}

      {!showImportCSV && isLoading && (
        <Card className="p-8 text-center">
          <p className="text-gray-500">Loading users...</p>
        </Card>
      )}

      {!showImportCSV && error && (
        <Card className="p-4 bg-red-50 dark:bg-red-900/20 border-red-200">
          <p className="text-red-600 dark:text-red-400">{error}</p>
        </Card>
      )}

      {!showImportCSV && !isLoading && users.length > 0 && (
        <Card className="overflow-hidden">
          <div className="p-4 border-b">
            <Input
              type="text"
              placeholder="Rechercher (email, nom, prénom, matricule)"
              value={userSearch}
              onChange={(e) => setUserSearch(e.target.value)}
              className="dark:bg-gray-700 dark:border-gray-600 dark:text-white"
            />
          </div>
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-gray-100 dark:bg-gray-900 border-b">
                <tr>
                  <th className="px-6 py-3 text-left text-sm font-semibold">Email</th>
                  <th className="px-6 py-3 text-left text-sm font-semibold">Matricule</th>
                  <th className="px-6 py-3 text-left text-sm font-semibold">Roles</th>
                  <th className="px-6 py-3 text-left text-sm font-semibold">Organization</th>
                  <th className="px-6 py-3 text-left text-sm font-semibold">Groups</th>
                  <th className="px-6 py-3 text-left text-sm font-semibold">Status</th>
                  <th className="px-6 py-3 text-left text-sm font-semibold">Actions</th>
                </tr>
              </thead>
              <tbody>
                {(() => {
                  const filteredUsers = users.filter(user => {
                    const query = userSearch.toLowerCase();
                    return (
                      user.email?.toLowerCase().includes(query) ||
                      user.nom?.toLowerCase().includes(query) ||
                      user.prenom?.toLowerCase().includes(query) ||
                      user.matricule?.toLowerCase().includes(query)
                    );
                  });
                  return filteredUsers.map((user) => (
                  <tr key={user.email} className="border-b hover:bg-gray-50 dark:hover:bg-gray-800">
                    <td className="px-6 py-4">
                      {editingId === user.email ? (
                        <Input type="email" value={formData.email} disabled className="dark:bg-gray-700 dark:border-gray-600 dark:text-white" />
                      ) : (
                        <p className="text-sm font-medium">{user.email}</p>
                      )}
                    </td>

                    <td className="px-6 py-4">
                      <p className="text-sm">{user.matricule || "-"}</p>
                    </td>

                    <td className="px-6 py-4">
                      {editingId === user.email ? (
                        <Select
                          value={formData.roles[0]}
                          onValueChange={(value) => setFormData({ ...formData, roles: [value] })}
                        >
                          <SelectTrigger className="dark:bg-gray-700 dark:border-gray-600 dark:text-white">
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="Formé">Student</SelectItem>
                            <SelectItem value="Formateur">Formateur</SelectItem>
                            {currentUser.roles?.[0] === "SuperAdmin" && (
                              <>
                                <SelectItem value="Admin">Admin</SelectItem>
                                <SelectItem value="SuperAdmin">SuperAdmin</SelectItem>
                              </>
                            )}
                          </SelectContent>
                        </Select>
                      ) : (
                        <div className="flex flex-wrap gap-1">
                          {user.roles?.map((role) => (
                            <span key={role} className="inline-block px-2 py-1 text-xs bg-blue-100 dark:bg-blue-900 text-blue-800 dark:text-blue-200 rounded">
                              {role}
                            </span>
                          ))}
                        </div>
                      )}
                    </td>

                    <td className="px-6 py-4">
                      <p className="text-sm">{user.organism_name || "-"}</p>
                    </td>

                    <td className="px-6 py-4">
                      {editingId === user.email ? (
                        <div className="relative">
                          <Input
                            placeholder="Type group name..."
                            value={groupSearch}
                            onChange={(e) => {
                              setGroupSearch(e.target.value);
                              setShowGroupSuggestions(true);
                            }}
                            onFocus={() => setShowGroupSuggestions(true)}
                            className="dark:bg-gray-700 dark:border-gray-600 dark:text-white text-sm"
                          />
                          {showGroupSuggestions && groupSearch && (
                            <div className="absolute top-full left-0 right-0 mt-1 bg-white dark:bg-gray-700 border border-gray-300 dark:border-gray-600 rounded shadow-lg max-h-40 overflow-y-auto z-10">
                              {groups
                                .filter((g) => g.name.toLowerCase().includes(groupSearch.toLowerCase()))
                                .map((group) => (
                                  <div
                                    key={group.id}
                                    onClick={() => {
                                      setFormData({ ...formData, group_id: group.id });
                                      setGroupSearch(group.name);
                                      setShowGroupSuggestions(false);
                                    }}
                                    className="px-4 py-2 hover:bg-blue-50 dark:hover:bg-blue-900/30 cursor-pointer text-sm"
                                  >
                                    {group.name}
                                  </div>
                                ))}
                              {groups.filter((g) => g.name.toLowerCase().includes(groupSearch.toLowerCase())).length === 0 && (
                                <div className="px-4 py-2 text-sm text-gray-500 dark:text-gray-400">No groups found</div>
                              )}
                            </div>
                          )}
                        </div>
                      ) : (
                        <>
                          {user.group_names && user.group_names.length > 0 ? (
                            <div className="flex flex-wrap gap-1">
                              {user.group_names.map((group) => (
                                <span key={group} className="inline-block px-2 py-1 text-xs bg-purple-100 dark:bg-purple-900 text-purple-800 dark:text-purple-200 rounded">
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
                      {editingId === user.email ? (
                        <label className="flex items-center gap-2 cursor-pointer">
                          <input
                            type="checkbox"
                            checked={formData.is_active}
                            onChange={(e) => setFormData({ ...formData, is_active: e.target.checked })}
                            className="w-4 h-4"
                          />
                          <span className="text-sm">Active</span>
                        </label>
                      ) : (
                        <div className="flex items-center gap-2">
                          {user.is_active ? (
                            <>
                              <CheckCircle className="w-4 h-4 text-green-500" />
                              <span className="text-sm">Active</span>
                            </>
                          ) : (
                            <span className="text-sm text-gray-500">Inactive</span>
                          )}
                        </div>
                      )}
                    </td>

                    <td className="px-6 py-4">
                      <div className="flex gap-2">
                        {editingId === user.email ? (
                          <>
                            <button onClick={() => handleUpdateUser(user.email)} className="p-2 hover:bg-green-100 dark:hover:bg-green-900/30 rounded" title="Save changes">
                              <Save className="w-4 h-4 text-green-500" />
                            </button>
                            <button onClick={resetForm} className="p-2 hover:bg-gray-200 dark:hover:bg-gray-700 rounded" title="Cancel">
                              <X className="w-4 h-4 text-gray-500" />
                            </button>
                          </>
                        ) : (
                          <>
                            <button onClick={() => startEdit(user)} className="p-2 hover:bg-blue-100 dark:hover:bg-blue-900/30 rounded" title="Edit user">
                              <Edit2 className="w-4 h-4 text-blue-500" />
                            </button>
                            {user.email !== currentUser.email && (
                              <button onClick={() => handleDeleteUser(user.email)} className="p-2 hover:bg-red-100 dark:hover:bg-red-900/30 rounded" title="Delete user">
                                <Trash2 className="w-4 h-4 text-red-500" />
                              </button>
                            )}
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                  ));
                })()}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {!showImportCSV && !isLoading && users.length === 0 && (
        <Card className="p-8 text-center">
          <Users className="w-12 h-12 mx-auto text-gray-300 mb-4" />
          <p className="text-gray-500 mb-4">No users found</p>
          <Button onClick={startCreate} className="bg-blue-500 hover:bg-blue-600 text-white">
            <Plus className="w-4 h-4 mr-2" />
            Create First User
          </Button>
        </Card>
      )}
    </div>
  );
};

export default UsersManagementContent;
