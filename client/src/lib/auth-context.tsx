import { ReactNode } from 'react';
import { PrivyProvider, usePrivy, useWallets } from '@privy-io/react-auth';

const PRIVY_APP_ID = import.meta.env.VITE_PRIVY_APP_ID || '';

console.log('[Auth Context] Privy App ID loaded:', PRIVY_APP_ID ? 'YES' : 'NO', 
  '(length:', PRIVY_APP_ID.length, ')');

export function CrossmintAuthWrapper({ children }: { children: ReactNode }) {
  if (!PRIVY_APP_ID) {
    console.error('[Auth Context] VITE_PRIVY_APP_ID is not defined!');
    return <div style={{ padding: '20px', color: 'red' }}>
      Error: Privy App ID not configured. Please check environment variables.
    </div>;
  }

  return (
    <PrivyProvider
      appId={PRIVY_APP_ID}
      config={{
        loginMethods: ['email', 'wallet', 'google', 'twitter', 'farcaster'],
        appearance: {
          theme: 'dark',
          accentColor: '#00ff9d',
          logo: undefined,
          showWalletLoginFirst: false,
        },
        embeddedWallets: {
          ethereum: {
            createOnLogin: 'users-without-wallets',
          },
        },
      }}
    >
      {children}
    </PrivyProvider>
  );
}

export function useAuth() {
  const { user, login, logout, ready, authenticated } = usePrivy();
  const { wallets } = useWallets();
  
  const embeddedWallet = wallets.find(
    (wallet) => wallet.walletClientType === 'privy'
  );
  
  const externalWallet = wallets.find(
    (wallet) => wallet.walletClientType !== 'privy'
  );
  
  const primaryWallet = embeddedWallet || externalWallet;
  
  return {
    user: user,
    login: login,
    logout: logout,
    status: ready ? (authenticated ? 'logged-in' : 'logged-out') : 'initializing',
    walletAddress: primaryWallet?.address || null,
  };
}
