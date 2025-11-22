
export type TriggerType = 'RISK' | 'OPPORTUNITY' | 'HEALTH';
export type TriggerStatus = 'PENDING' | 'VOTING' | 'EXECUTING' | 'COMPLETED' | 'FAILED' | 'EXPIRED';

export interface Action {
  id: string;
  description: string;
  type: string;
}

export interface Vote {
  choiceId: string;
  count: number;
  percentage: number;
}

export interface Trigger {
  id: string;
  type: TriggerType;
  title: string;
  description: string;
  status: TriggerStatus;
  createdAt: string;
  expiresAt: string;
  actions: Action[];
  votes: Vote[];
  totalVotes: number;
}

const NOW = new Date();

export const MOCK_TRIGGERS: Trigger[] = [
  {
    id: 'trig-001',
    type: 'RISK',
    title: 'Liquidation Risk Alert',
    description: 'ETH-A Vault #4420 collateral ratio dropped below 150%. Immediate action required to prevent liquidation.',
    status: 'VOTING',
    createdAt: new Date(NOW.getTime() - 1000 * 60 * 10).toISOString(), // 10 mins ago
    expiresAt: new Date(NOW.getTime() + 1000 * 60 * 5).toISOString(), // 5 mins left
    actions: [
      { id: 'act-1', description: 'Repay Debt (500 DAI)', type: 'repay' },
      { id: 'act-2', description: 'Add Collateral (2 ETH)', type: 'deposit' }
    ],
    votes: [
      { choiceId: 'act-1', count: 1250, percentage: 65 },
      { choiceId: 'act-2', count: 670, percentage: 35 }
    ],
    totalVotes: 1920
  },
  {
    id: 'trig-002',
    type: 'OPPORTUNITY',
    title: 'Yield Arbitrage Opportunity',
    description: 'Detected 4.2% APY spread between Aave v3 and Compound v3 for USDC. Recommended strategy: Flash loan arb.',
    status: 'VOTING',
    createdAt: new Date(NOW.getTime() - 1000 * 60 * 2).toISOString(), // 2 mins ago
    expiresAt: new Date(NOW.getTime() + 1000 * 60 * 15).toISOString(), // 15 mins left
    actions: [
      { id: 'act-3', description: 'Execute Flash Loan Arb', type: 'execute_arb' },
      { id: 'act-4', description: 'Ignore', type: 'ignore' }
    ],
    votes: [
      { choiceId: 'act-3', count: 3400, percentage: 92 },
      { choiceId: 'act-4', count: 295, percentage: 8 }
    ],
    totalVotes: 3695
  },
  {
    id: 'trig-003',
    type: 'HEALTH',
    title: 'Protocol Governance Vote',
    description: 'Proposal AIP-88: Increase LTV for WBTC from 70% to 75%.',
    status: 'VOTING',
    createdAt: new Date(NOW.getTime() - 1000 * 60 * 60 * 24).toISOString(), // 1 day ago
    expiresAt: new Date(NOW.getTime() + 1000 * 60 * 60 * 48).toISOString(), // 2 days left
    actions: [
      { id: 'act-5', description: 'Vote FOR', type: 'vote_for' },
      { id: 'act-6', description: 'Vote AGAINST', type: 'vote_against' }
    ],
    votes: [
      { choiceId: 'act-5', count: 15000, percentage: 45 },
      { choiceId: 'act-6', count: 18300, percentage: 55 }
    ],
    totalVotes: 33300
  },
  {
    id: 'trig-004',
    type: 'RISK',
    title: 'Oracle Deviation Warning',
    description: 'Chainlink ETH/USD price deviating 2% from Uniswap TWAP. Potential manipulation attack vector.',
    status: 'COMPLETED',
    createdAt: new Date(NOW.getTime() - 1000 * 60 * 60 * 5).toISOString(), // 5 hours ago
    expiresAt: new Date(NOW.getTime() - 1000 * 60 * 60 * 4).toISOString(), // Expired 4 hours ago
    actions: [
      { id: 'act-7', description: 'Pause Borrowing', type: 'pause' },
      { id: 'act-8', description: 'No Action', type: 'ignore' }
    ],
    votes: [
      { choiceId: 'act-7', count: 500, percentage: 100 },
      { choiceId: 'act-8', count: 0, percentage: 0 }
    ],
    totalVotes: 500
  }
];
