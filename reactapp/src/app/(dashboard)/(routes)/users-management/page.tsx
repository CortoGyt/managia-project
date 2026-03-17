"use client";

import React, { useState, useEffect, useCallback } from "react";
import { useRouter } from "next/navigation";
import Navbar from "@/components/navbar/navbar";
import withAuth from "@/src/hocs/withauth";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { useUser } from "@/components/user/UserContext";
import { Heading } from "@/components/format/heading";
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

const UsersManagementPage = () => {
  const router = useRouter();
  const { user: currentUser } = useUser();
  const authFetch = useAuthFetch();

  // State management
  const [users, setUsers] = useState<User[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [isCreating, setIsCreating] = useState(false);
  const [showImportCSV, setShowImportCSV] = useState(false);

  // Form state
  const [formData, setFormData] = useState({
    email: "",
    roles: ["Formé"],
    is_active: true,
    organism_id: "",
    group_id: "",
  });

  // Check authorization
  useEffect(() => {
    if (currentUser && !currentUser.roles?.some(role => ["SuperAdmin", "Admin", "Formateur"].includes(role))) {
      router.push("/dashboard");
    }
  }, [currentUser, router]);

  // Fetch accessible users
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

  // Fetch users on mount
  useEffect(() => {
    fetchUsers();
  }, [fetchUsers]);

  // Handle creating new user
  const handleCreateUser = async () => {
    // Validate required fields
    if (!formData.email || !formData.organism_id) {
      alert("Email and Organization are required");
      return;
    }

    // Group is required for Formateur and Formé roles
    if (["Formateur", "Formé"].includes(formData.roles[0]) && !formData.group_id) {
      alert(`Group is required for ${formData.roles[0]} role`);
      return;
    }

    try {
      const result = await authFetch<User>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/users/management/create`,
        {
          method: "POST",
          body: JSON.stringify({
            email: formData.email,
            roles: formData.roles,
            is_active: formData.is_active,
            organism_id: formData.organism_id,
            group_id: formData.group_id || null,
            // No password sent - backend will set to PENDING and send password reset email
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

  // Handle updating user
  const handleUpdateUser = async (email: string) => {
    const user = users.find((u) => u.email === email);
    if (!user) return;

    // Group is required for Formateur and Formé roles
    if (["Formateur", "Formé"].includes(formData.roles[0]) && !formData.group_id) {
      alert(`Group is required for ${formData.roles[0]} role`);
      return;
    }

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

  // Handle deleting user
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
      roles: ["Formé"],
      is_active: true,
      organism_id: "",
      group_id: "",
    });
    setEditingId(null);
    setIsCreating(false);
  };

  const startEdit = (user: User) => {
    setEditingId(user.email);
    setFormData({
      email: user.email,
      roles: user.roles || ["Formé"],
      is_active: user.is_active,
      organism_id: user.organism_id || "",
      group_id: user.group_id || "",
    });
  };

  const startCreate = () => {
    resetForm();
    setIsCreating(true);
  };

  if (!currentUser || !["SuperAdmin", "Admin", "Formateur"].includes(currentUser.roles?.[0])) {
    return null;
  }

  return (
    <div className="bg-white dark:bg-[#111827] min-h-screen">
      <Navbar />
      <Heading
        title="User Management"
        description="Manage users based on your role and organization"
        icon={Users}
        iconColor="text-blue-500"
        bgColor="bg-blue-500/10"
      />

      
            <div className="px-4 md:px-20 lg:px-32 py-8">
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

        {/* CSV Import Section - Displayed at top when active */}
        {showImportCSV && (
          <Card className="p-6 mb-8 bg-gradient-to-br from-green-50 to-blue-50 dark:from-green-900/20 dark:to-blue-900/20 border-green-200 dark:border-green-700">
            <h2 className="text-2xl font-bold mb-4">Import Users from CSV</h2>
            <UserImportCSV onImportComplete={() => {
              fetchUsers();
              setShowImportCSV(false);
            }} />
          </Card>
        )}

        {/* Create User Section - Hidden when showing CSV */}
        {!showImportCSV && isCreating && (
          <Card className="p-6 mb-8 bg-blue-50 dark:bg-blue-900/20 border-blue-200">
            <div className="flex justify-between items-center mb-4">
              <h3 className="text-lg font-semibold">Create New User</h3>
              <button
                onClick={resetForm}
                className="p-1 hover:bg-gray-200 dark:hover:bg-gray-700 rounded"
              >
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
                  onChange={(e) =>
                    setFormData({ ...formData, email: e.target.value })
                  }
                  className="dark:bg-gray-700 dark:border-gray-600 dark:text-white"
                />
              </div>

              <div>
                <label className="block text-sm font-medium mb-2">Role</label>
                <Select
                  value={formData.roles[0]}
                  onValueChange={(value) =>
                    setFormData({ ...formData, roles: [value] })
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
                <Input
                  placeholder="Organization ID"
                  value={formData.organism_id}
                  onChange={(e) =>
                    setFormData({ ...formData, organism_id: e.target.value })
                  }
                  className="dark:bg-gray-700 dark:border-gray-600 dark:text-white"
                />
              </div>

              {["Formateur", "Formé"].includes(formData.roles[0]) && (
                <div>
                  <label className="block text-sm font-medium mb-2">Group</label>
                  <Input
                    placeholder="Group ID"
                    value={formData.group_id}
                    onChange={(e) =>
                      setFormData({ ...formData, group_id: e.target.value })
                    }
                    className="dark:bg-gray-700 dark:border-gray-600 dark:text-white"
                  />
                </div>
              )}

              <div className="flex items-center gap-2 mt-6">
                <input
                  type="checkbox"
                  checked={formData.is_active}
                  onChange={(e) =>
                    setFormData({ ...formData, is_active: e.target.checked })
                  }
                  className="w-4 h-4"
                />
                <label className="text-sm font-medium">Active</label>
              </div>
            </div>

            <div className="flex gap-2 justify-end">
              <Button
                variant="outline"
                onClick={resetForm}
                className="dark:bg-gray-700 dark:border-gray-600 dark:text-white"
              >
                Cancel
              </Button>
              <Button
                onClick={handleCreateUser}
                className="bg-blue-500 hover:bg-blue-600 text-white"
              >
                <Plus className="w-4 h-4 mr-2" />
                Create User
              </Button>
            </div>
          </Card>
        )}

        {/* Create Button */}
        {!showImportCSV && !isCreating && (
          <div className="mb-6">
            <Button
              onClick={startCreate}
              className="bg-blue-500 hover:bg-blue-600 text-white"
            >
              <Plus className="w-4 h-4 mr-2" />
              New User
            </Button>
          </div>
        )}

        {/* Loading State */}
        {!showImportCSV && isLoading && (
          <Card className="p-8 text-center">
            <p className="text-gray-500">Loading users...</p>
          </Card>
        )}

        {/* Error State */}
        {!showImportCSV && error && (
          <Card className="p-4 bg-red-50 dark:bg-red-900/20 border-red-200">
            <p className="text-red-600 dark:text-red-400">{error}</p>
          </Card>
        )}

        {/* Users Table */}
        {!showImportCSV && !isLoading && users.length > 0 && (
          <Card className="overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead className="bg-gray-100 dark:bg-gray-900 border-b">
                  <tr>
                    <th className="px-6 py-3 text-left text-sm font-semibold">Email</th>
                    <th className="px-6 py-3 text-left text-sm font-semibold">Roles</th>
                    <th className="px-6 py-3 text-left text-sm font-semibold">Status</th>
                    <th className="px-6 py-3 text-left text-sm font-semibold">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {users.map((user) => (
                    <tr key={user.email} className="border-b hover:bg-gray-50 dark:hover:bg-gray-800">
                      <td className="px-6 py-4">
                        {editingId === user.email ? (
                          <Input
                            type="email"
                            value={formData.email}
                            disabled
                            className="dark:bg-gray-700 dark:border-gray-600 dark:text-white"
                          />
                        ) : (
                          <p className="text-sm font-medium">{user.email}</p>
                        )}
                      </td>

                      <td className="px-6 py-4">
                        {editingId === user.email ? (
                          <Select
                            value={formData.roles[0]}
                            onValueChange={(value) =>
                              setFormData({ ...formData, roles: [value] })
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
                        ) : (
                          <div className="flex flex-wrap gap-1">
                            {user.roles?.map((role) => (
                              <span
                                key={role}
                                className="inline-block px-2 py-1 text-xs bg-blue-100 dark:bg-blue-900 text-blue-800 dark:text-blue-200 rounded"
                              >
                                {role}
                              </span>
                            ))}
                          </div>
                        )}
                      </td>

                      <td className="px-6 py-4">
                        {editingId === user.email ? (
                          <label className="flex items-center gap-2 cursor-pointer">
                            <input
                              type="checkbox"
                              checked={formData.is_active}
                              onChange={(e) =>
                                setFormData({ ...formData, is_active: e.target.checked })
                              }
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
                              <button
                                onClick={() => handleUpdateUser(user.email)}
                                className="p-2 hover:bg-green-100 dark:hover:bg-green-900/30 rounded"
                                title="Save changes"
                              >
                                <Save className="w-4 h-4 text-green-500" />
                              </button>
                              <button
                                onClick={resetForm}
                                className="p-2 hover:bg-gray-200 dark:hover:bg-gray-700 rounded"
                                title="Cancel"
                              >
                                <X className="w-4 h-4 text-gray-500" />
                              </button>
                            </>
                          ) : (
                            <>
                              <button
                                onClick={() => startEdit(user)}
                                className="p-2 hover:bg-blue-100 dark:hover:bg-blue-900/30 rounded"
                                title="Edit user"
                              >
                                <Edit2 className="w-4 h-4 text-blue-500" />
                              </button>
                              {user.email !== currentUser.email && (
                                <button
                                  onClick={() => handleDeleteUser(user.email)}
                                  className="p-2 hover:bg-red-100 dark:hover:bg-red-900/30 rounded"
                                  title="Delete user"
                                >
                                  <Trash2 className="w-4 h-4 text-red-500" />
                                </button>
                              )}
                            </>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        )}

        {/* Empty State */}
        {!showImportCSV && !isLoading && users.length === 0 && (
          <Card className="p-8 text-center">
            <Users className="w-12 h-12 mx-auto text-gray-300 mb-4" />
            <p className="text-gray-500 mb-4">No users found</p>
            <Button
              onClick={startCreate}
              className="bg-blue-500 hover:bg-blue-600 text-white"
            >
              <Plus className="w-4 h-4 mr-2" />
              Create First User
            </Button>
          </Card>
        )}
      </div>
    </div>
  );
};

export default withAuth(UsersManagementPage);
