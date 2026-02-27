import { useRouter } from 'next/navigation';
import React, { useEffect, ComponentType } from 'react';
import { WithAuthProps } from '@/types';
import { useAuthFetch } from '@/hooks/useAuthFetch';

export default function withAuth<P extends WithAuthProps>(WrappedComponent: ComponentType<P>) {
  const WithAuthComponent = (props: P) => {
    const Router = useRouter();
    const authFetch = useAuthFetch();

    useEffect(() => {
      const checkTokenValidity = async () => {
        try {
          // Try to fetch user info to validate the session
          const result = await authFetch(
            `${process.env.NEXT_PUBLIC_API_BASE_URL}/users/users/me`,
            { method: 'GET' }
          );

          // If result is null, it means authFetch handled a 401 and redirected
          if (result === null) {
            Router.replace('/sign-in');
          }
        } catch (error) {
          console.error('Token validation error:', error);
          Router.replace('/sign-in');
        }
      };

      checkTokenValidity();
    }, [Router, authFetch]);

    return <WrappedComponent {...props} />;
  };

  WithAuthComponent.displayName = `WithAuth(${getDisplayName(WrappedComponent)})`;

  return WithAuthComponent;
};

function getDisplayName(WrappedComponent: ComponentType<any>) {
  return WrappedComponent.displayName || WrappedComponent.name || 'Component';
}
