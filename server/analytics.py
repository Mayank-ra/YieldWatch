import aiohttp
import asyncio
from typing import List, Dict, Optional
from datetime import datetime, timedelta
import json

class DeFiLlamaAnalytics:
    def __init__(self, db_session_factory, telegram_bot=None):
        self.session_factory = db_session_factory
        self.telegram_bot = telegram_bot
        self.active_rules = []
        self.seen_hacks = set()
        self.scan_lock = asyncio.Lock()  # Prevent concurrent scans
        
        self.api_urls = {
            'yields': 'https://yields.llama.fi/pools',
            'protocol': 'https://api.llama.fi/protocol',
            'prices': 'https://coins.llama.fi/prices/current',
            'hacks': 'https://api.llama.fi/hacks'
        }
        
    async def load_active_rules(self):
        """Load active trigger rules from database"""
        from main import TriggerRuleDB
        
        db = self.session_factory()
        try:
            rules = db.query(TriggerRuleDB).filter(TriggerRuleDB.is_active == 1).all()
            self.active_rules = []
            
            for rule in rules:
                self.active_rules.append({
                    'id': rule.id,
                    'name': rule.name,
                    'type': rule.trigger_type.value,
                    'parameters': json.loads(rule.parameters),
                    'vote_options': json.loads(rule.vote_options)
                })
            
            print(f"[Analytics] Loaded {len(self.active_rules)} active rules")
            return self.active_rules
        except Exception as e:
            print(f"[Analytics] Error loading rules: {e}")
            return []
        finally:
            db.close()
    
    async def fetch_json(self, url: str) -> Optional[Dict]:
        """Generic JSON fetcher with error handling"""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=30) as response:
                    if response.status == 200:
                        return await response.json()
                    else:
                        print(f"[Analytics] Error fetching {url}: Status {response.status}")
                        return None
        except Exception as e:
            print(f"[Analytics] Exception fetching {url}: {e}")
            return None
    
    def build_trigger(self, rule: Dict, trigger_type: str, title: str, description: str, 
                     pool_id: str = None, metadata: Dict = None) -> Dict:
        """Build trigger data structure from rule and match"""
        from main import TriggerDB, TriggerTypeEnum, TriggerStatusEnum
        
        db = self.session_factory()
        try:
            if pool_id:
                existing = db.query(TriggerDB).filter(
                    TriggerDB.pool_id == pool_id,
                    TriggerDB.status.in_([TriggerStatusEnum.PENDING, TriggerStatusEnum.VOTING, TriggerStatusEnum.EXECUTING])
                ).first()
                
                if existing:
                    return None
            
            trigger_count = db.query(TriggerDB).count()
            trigger_id = f"trig-{str(trigger_count + 1).zfill(3)}"
            
            vote_options = rule.get('vote_options', ['Approve', 'Reject'])
            actions_json = json.dumps([
                {
                    "id": f"option_{i}",
                    "description": option,
                    "type": "action"
                }
                for i, option in enumerate(vote_options)
            ])
            
            expires_at = datetime.utcnow() + timedelta(hours=24)
            
            trigger_type_enum = {
                'OPPORTUNITY': TriggerTypeEnum.OPPORTUNITY,
                'RISK': TriggerTypeEnum.RISK,
                'HEALTH': TriggerTypeEnum.HEALTH
            }.get(trigger_type, TriggerTypeEnum.OPPORTUNITY)
            
            new_trigger = TriggerDB(
                id=trigger_id,
                type=trigger_type_enum,
                title=title,
                description=description,
                status=TriggerStatusEnum.PENDING,
                expires_at=expires_at,
                actions_json=actions_json,
                pool_id=pool_id
            )
            
            db.add(new_trigger)
            db.commit()
            db.refresh(new_trigger)
            
            print(f"[Analytics] Created trigger {trigger_id}: {title}")
            
            result = {
                "trigger_id": trigger_id,
                "title": title,
                "description": description,
                "rule_name": rule['name'],
                "trigger": new_trigger
            }
            
            if metadata:
                result.update(metadata)
            
            return result
            
        except Exception as e:
            db.rollback()
            print(f"[Analytics] Error creating trigger: {e}")
            return None
        finally:
            db.close()
    
    async def execute_yield_rules(self) -> List[Dict]:
        """Execute YIELD rules: Fetch yields, filter stablecoin pools with apy>12, tvl>1M"""
        yield_rules = [r for r in self.active_rules if r['type'] == 'YIELD']
        if not yield_rules:
            return []
        
        print(f"[Analytics] Executing {len(yield_rules)} YIELD rules")
        
        data = await self.fetch_json(self.api_urls['yields'])
        if not data or 'data' not in data:
            print("[Analytics] Failed to fetch yields data")
            return []
        
        pools = data['data']
        print(f"[Analytics] Fetched {len(pools)} yield pools")
        
        created_triggers = []
        
        for rule in yield_rules:
            params = rule['parameters']
            min_apy = params.get('min_apy', 12)
            min_tvl = params.get('min_tvl', 1_000_000)
            chain_filter = params.get('chain')
            token_filter = params.get('token')
            
            matches = 0
            for pool in pools:
                if matches >= 5:
                    break
                
                apy = pool.get('apy', 0) or 0
                tvl = pool.get('tvlUsd', 0) or 0
                stablecoin = pool.get('stablecoin', False)
                chain = pool.get('chain', '')
                symbol = pool.get('symbol', '')
                
                if not stablecoin:
                    continue
                
                if apy < min_apy or tvl < min_tvl:
                    continue
                
                if chain_filter and chain_filter.lower() not in chain.lower():
                    continue
                
                if token_filter and token_filter.upper() not in symbol.upper():
                    continue
                
                pool_id = pool.get('pool', f"pool-{matches}")
                project = pool.get('project', 'Unknown')
                
                title = f"{rule['name']}: {symbol} on {project}"
                description = f"Stablecoin yield: {apy:.2f}% APY on {chain}. TVL: ${tvl:,.0f}. Action: Deposit"
                
                trigger_info = self.build_trigger(
                    rule=rule,
                    trigger_type='OPPORTUNITY',
                    title=title,
                    description=description,
                    pool_id=f"{pool_id}-rule-{rule['id']}",
                    metadata={'apy': apy, 'tvl': tvl, 'project': project, 'chain': chain}
                )
                
                if trigger_info:
                    created_triggers.append(trigger_info)
                    matches += 1
            
            print(f"[Analytics] Rule '{rule['name']}' created {matches} triggers")
        
        return created_triggers
    
    async def execute_risk_rules(self) -> List[Dict]:
        """Execute RISK_TVL rules: Fetch protocol TVL, trigger if change_1d < -15%"""
        risk_rules = [r for r in self.active_rules if r['type'] == 'RISK_TVL']
        if not risk_rules:
            return []
        
        print(f"[Analytics] Executing {len(risk_rules)} RISK_TVL rules")
        created_triggers = []
        
        for rule in risk_rules:
            params = rule['parameters']
            protocol_slug = params.get('protocol_slug')
            max_drop_percent = params.get('max_tvl_drop_percent', 15)
            
            if not protocol_slug:
                continue
            
            url = f"{self.api_urls['protocol']}/{protocol_slug}"
            data = await self.fetch_json(url)
            
            if not data:
                continue
            
            change_1d = data.get('change_1d')
            if change_1d is None:
                continue
            
            if change_1d < -max_drop_percent:
                tvl = data.get('tvl', 0)
                name = data.get('name', protocol_slug)
                
                title = f"{rule['name']}: {name} TVL Drop Alert"
                description = f"Protocol TVL dropped {abs(change_1d):.2f}% in 24h (threshold: {max_drop_percent}%). Current TVL: ${tvl:,.0f}. Action: Withdraw"
                
                trigger_info = self.build_trigger(
                    rule=rule,
                    trigger_type='RISK',
                    title=title,
                    description=description,
                    pool_id=f"risk-{protocol_slug}-rule-{rule['id']}",
                    metadata={'change_1d': change_1d, 'protocol': name}
                )
                
                if trigger_info:
                    created_triggers.append(trigger_info)
                    print(f"[Analytics] Created RISK trigger for {name}")
        
        return created_triggers
    
    async def execute_liquidation_rules(self) -> List[Dict]:
        """Execute LIQUIDATION rules: Calculate utilization, trigger if exceeds threshold"""
        liquidation_rules = [r for r in self.active_rules if r['type'] == 'LIQUIDATION']
        if not liquidation_rules:
            return []
        
        print(f"[Analytics] Executing {len(liquidation_rules)} LIQUIDATION rules")
        created_triggers = []
        
        for rule in liquidation_rules:
            params = rule['parameters']
            protocol = params.get('protocol')
            health_threshold = params.get('health_factor_threshold', 1.2)
            max_utilization = 1.0 / health_threshold if health_threshold > 0 else 0.90
            
            if not protocol:
                continue
            
            url = f"{self.api_urls['protocol']}/{protocol.lower()}"
            data = await self.fetch_json(url)
            
            if not data:
                continue
            
            total_borrow = data.get('totalBorrowUsd', 0) or data.get('totalBorrowedUSD', 0)
            tvl = data.get('tvl', 0)
            
            if tvl == 0 or total_borrow == 0:
                continue
            
            utilization = total_borrow / tvl if tvl > 0 else 0
            
            if utilization > max_utilization:
                name = data.get('name', protocol)
                
                title = f"{rule['name']}: {name} High Utilization Alert"
                description = f"Protocol utilization at {utilization*100:.1f}% (threshold: {max_utilization*100:.1f}%, health factor: {health_threshold}). Total borrowed: ${total_borrow:,.0f}. Action: Repay"
                
                trigger_info = self.build_trigger(
                    rule=rule,
                    trigger_type='HEALTH',
                    title=title,
                    description=description,
                    pool_id=f"liquidation-{protocol}-rule-{rule['id']}",
                    metadata={'utilization': utilization, 'protocol': name}
                )
                
                if trigger_info:
                    created_triggers.append(trigger_info)
                    print(f"[Analytics] Created LIQUIDATION trigger for {name}")
        
        return created_triggers
    
    async def execute_peg_rules(self) -> List[Dict]:
        """Execute PEG rules: Fetch stablecoin prices, trigger if < 0.98"""
        peg_rules = [r for r in self.active_rules if r['type'] == 'PEG']
        if not peg_rules:
            return []
        
        print(f"[Analytics] Executing {len(peg_rules)} PEG rules")
        created_triggers = []
        
        for rule in peg_rules:
            params = rule['parameters']
            token_address = params.get('token_address')
            threshold_price = params.get('threshold_price', 0.98)
            
            if not token_address:
                continue
            
            url = f"{self.api_urls['prices']}/{token_address}"
            data = await self.fetch_json(url)
            
            if not data or 'coins' not in data:
                continue
            
            coin_data = data['coins'].get(token_address)
            if not coin_data:
                continue
            
            price = coin_data.get('price', 1.0)
            symbol = coin_data.get('symbol', 'Token')
            
            if price < threshold_price:
                deviation = ((1.0 - price) / 1.0) * 100
                
                title = f"{rule['name']}: {symbol} Peg Deviation"
                description = f"{symbol} trading at ${price:.4f} (threshold: ${threshold_price}). Deviation: {deviation:.2f}%. Action: Swap"
                
                trigger_info = self.build_trigger(
                    rule=rule,
                    trigger_type='RISK',
                    title=title,
                    description=description,
                    pool_id=f"peg-{token_address}-rule-{rule['id']}",
                    metadata={'price': price, 'deviation': deviation, 'symbol': symbol}
                )
                
                if trigger_info:
                    created_triggers.append(trigger_info)
                    print(f"[Analytics] Created PEG trigger for {symbol}")
        
        return created_triggers
    
    async def execute_hack_rules(self) -> List[Dict]:
        """Execute HACK rules: Monitor for new hacks on tracked protocols"""
        hack_rules = [r for r in self.active_rules if r['type'] == 'HACK']
        if not hack_rules:
            return []
        
        print(f"[Analytics] Executing {len(hack_rules)} HACK rules")
        
        data = await self.fetch_json(self.api_urls['hacks'])
        if not data:
            print("[Analytics] Failed to fetch hacks data")
            return []
        
        hacks_list = data if isinstance(data, list) else data.get('hacks', data.get('Hacks', []))
        
        if not hacks_list:
            print("[Analytics] No hacks data found")
            return []
        
        created_triggers = []
        
        for rule in hack_rules:
            params = rule.get('parameters', {})
            tracked_protocols = params.get('protocol_slugs', [])
            
            for hack in hacks_list[:10]:
                hack_id = f"{hack.get('name', 'unknown')}-{hack.get('date', 'unknown')}"
                rule_specific_hack_id = f"{hack_id}-rule-{rule['id']}"
                
                if rule_specific_hack_id in self.seen_hacks:
                    continue
                
                name = hack.get('name', 'Unknown Protocol')
                slug = hack.get('slug') or hack.get('project') or name.lower().replace(' ', '-')
                
                if tracked_protocols and slug.lower() not in [p.lower() for p in tracked_protocols]:
                    continue
                
                self.seen_hacks.add(rule_specific_hack_id)
                
                amount = hack.get('amount', 0)
                technique = hack.get('technique', 'Unknown')
                date = hack.get('date', 'Unknown')
                
                title = f"{rule['name']}: {name} Security Incident"
                description = f"Security incident detected on {date}. Amount: ${amount:,.0f}. Technique: {technique}. Action: Revoke"
                
                trigger_info = self.build_trigger(
                    rule=rule,
                    trigger_type='RISK',
                    title=title,
                    description=description,
                    pool_id=f"hack-{hack_id}-rule-{rule['id']}",
                    metadata={'amount': amount, 'technique': technique, 'protocol': name}
                )
                
                if trigger_info:
                    created_triggers.append(trigger_info)
                    print(f"[Analytics] Created HACK trigger for {name}")
        
        return created_triggers
    
    async def notify_telegram(self, trigger_info: Dict):
        """Send Telegram notification for new trigger"""
        if not self.telegram_bot or not self.telegram_bot.is_enabled():
            return
        
        try:
            trigger = trigger_info.get('trigger')
            if not trigger:
                return
            
            actions_list = json.loads(trigger.actions_json)
            await self.telegram_bot.send_trigger_notification(
                trigger_id=trigger_info['trigger_id'],
                trigger_type=trigger.type.value,
                title=trigger_info['title'],
                description=trigger_info['description'],
                actions=actions_list,
                apy=trigger_info.get('apy'),
                tvl=trigger_info.get('tvl'),
                project=trigger_info.get('project')
            )
        except Exception as e:
            print(f"[Analytics] Error sending Telegram notification: {e}")
    
    async def scan_and_create_triggers(self):
        """Main scanning function - dispatch to all rule executors with concurrency lock"""
        # Try to acquire lock - skip if another scan is running
        if self.scan_lock.locked():
            print("[Analytics] Scan already in progress - skipping duplicate request")
            return []
        
        async with self.scan_lock:
            print("[Analytics] Starting rule-based scan...")
            
            await self.load_active_rules()
            
            if not self.active_rules:
                print("[Analytics] No active rules configured. Skipping scan.")
                return []
            
            all_triggers = []
            
            yield_triggers = await self.execute_yield_rules()
            all_triggers.extend(yield_triggers)
            
            risk_triggers = await self.execute_risk_rules()
            all_triggers.extend(risk_triggers)
            
            liquidation_triggers = await self.execute_liquidation_rules()
            all_triggers.extend(liquidation_triggers)
            
            peg_triggers = await self.execute_peg_rules()
            all_triggers.extend(peg_triggers)
            
            hack_triggers = await self.execute_hack_rules()
            all_triggers.extend(hack_triggers)
            
            for trigger_info in all_triggers:
                await self.notify_telegram(trigger_info)
            
            print(f"[Analytics] Total triggers created: {len(all_triggers)}")
            return all_triggers
    
    async def scan_single_rule(self, rule_id: int):
        """Scan only a specific rule - more efficient for immediate scans after rule creation"""
        # Wait for lock if another scan is running, then execute
        async with self.scan_lock:
            print(f"[Analytics] Starting targeted scan for rule ID {rule_id}...")
            
            from main import TriggerRuleDB
            
            db = self.session_factory()
            try:
                rule = db.query(TriggerRuleDB).filter(
                    TriggerRuleDB.id == rule_id,
                    TriggerRuleDB.is_active == 1
                ).first()
                
                if not rule:
                    print(f"[Analytics] Rule {rule_id} not found or inactive")
                    return []
                
                rule_dict = {
                    'id': rule.id,
                    'name': rule.name,
                    'type': rule.trigger_type.value,
                    'parameters': json.loads(rule.parameters),
                    'vote_options': json.loads(rule.vote_options)
                }
                
                # Save original state and prepare for single-rule execution
                original_rules = self.active_rules
                all_triggers = []
                
                try:
                    # Temporarily set active_rules to just this one rule
                    self.active_rules = [rule_dict]
                    
                    # Execute only the relevant rule type
                    if rule.trigger_type.value == 'YIELD':
                        yield_triggers = await self.execute_yield_rules()
                        all_triggers.extend(yield_triggers)
                    elif rule.trigger_type.value == 'RISK_TVL':
                        risk_triggers = await self.execute_risk_rules()
                        all_triggers.extend(risk_triggers)
                    elif rule.trigger_type.value == 'LIQUIDATION':
                        liquidation_triggers = await self.execute_liquidation_rules()
                        all_triggers.extend(liquidation_triggers)
                    elif rule.trigger_type.value == 'PEG':
                        peg_triggers = await self.execute_peg_rules()
                        all_triggers.extend(peg_triggers)
                    elif rule.trigger_type.value == 'HACK':
                        hack_triggers = await self.execute_hack_rules()
                        all_triggers.extend(hack_triggers)
                    
                    # Send notifications while still in try block
                    for trigger_info in all_triggers:
                        await self.notify_telegram(trigger_info)
                    
                    print(f"[Analytics] Rule '{rule.name}' created {len(all_triggers)} triggers")
                    
                finally:
                    # ALWAYS restore original active_rules, even if notifications fail
                    self.active_rules = original_rules
                
                return all_triggers
                
            finally:
                db.close()
    
    async def start_background_scanner(self, interval_minutes: int = 60):
        """Background task that runs the scanner periodically"""
        print(f"[Analytics] Background scanner started (interval: {interval_minutes} minutes)")
        
        while True:
            try:
                await self.scan_and_create_triggers()
            except Exception as e:
                print(f"[Analytics] Error in background scanner: {e}")
            
            await asyncio.sleep(interval_minutes * 60)
