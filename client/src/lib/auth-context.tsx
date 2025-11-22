import { ReactNode } from 'react';
import {
  CrossmintProvider,
  CrossmintAuthProvider,
  CrossmintWalletProvider,
  useAuth as useCrossmintAuth,
  useWallet as useCrossmintWallet,
} from '@crossmint/client-sdk-react-ui';

const CROSSMINT_API_KEY = import.meta.env.VITE_CROSSMINT_CLIENT_API_KEY || '';

console.log('[Auth Context] Crossmint API Key loaded:', CROSSMINT_API_KEY ? 'YES' : 'NO', 
  '(length:', CROSSMINT_API_KEY.length, ')');

export function CrossmintAuthWrapper({ children }: { children: ReactNode }) {
  if (!CROSSMINT_API_KEY) {
    console.error('[Auth Context] VITE_CROSSMINT_CLIENT_API_KEY is not defined!');
    return <div style={{ padding: '20px', color: 'red' }}>
      Error: Crossmint API key not configured. Please check environment variables.
    </div>;
  }

  return (
    <CrossmintProvider apiKey={CROSSMINT_API_KEY}>
      <CrossmintAuthProvider
        loginMethods={['email', 'google', 'twitter', 'farcaster']}
        authModalTitle="Sign in to DeFi Trigger Bot"
        appearance={{
          borderRadius: '8px',
          colors: {
            background: '#0a0a0a',
            textPrimary: '#ffffff',
            accent: '#00ff9d',
            buttonBackground: '#00ff9d',
          },
        }}
      >
        <CrossmintWalletProvider
          createOnLogin={{
            chain: 'arbitrum',
            signer: { type: 'email' },
          }}
        >
          {children}
        </CrossmintWalletProvider>
      </CrossmintAuthProvider>
    </CrossmintProvider>
  );
}

export function useAuth() {
  const auth = useCrossmintAuth();
  const { wallet } = useCrossmintWallet();
  
  return {
    user: auth.user,
    login: auth.login,
    logout: auth.logout,
    status: auth.status,
    walletAddress: wallet?.address || null,
  };
}
