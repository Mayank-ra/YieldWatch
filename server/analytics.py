import aiohttp
import asyncio
from typing import List, Dict, Optional
from datetime import datetime, timedelta
import json

class PythAnalytics:
    def __init__(self, db_session_factory, telegram_bot=None):
        self.session_factory = db_session_factory
        self.telegram_bot = telegram_bot
        self.active_rules = []
        self.seen_alerts = set()
        self.scan_lock = asyncio.Lock()
        
        # Pyth Network Hermes API for interest rates
        self.api_urls = {
            'hermes': 'https://hermes.pyth.network/v2/updates/price/latest'
        }
        
        # US Treasury Rate symbols (Pyth Rates Feeds launched Feb 2025)
        # We'll use these symbols to query Pyth's Hermes API
        # Format: "Rates.USXY" where XY is maturity (e.g., 10Y = 10-year)
        self.rate_symbols = {
            'US1M': 'Rates.US1M',
            'US3M': 'Rates.US3M',
            'US6M': 'Rates.US6M',
            'US1Y': 'Rates.US1Y',
            'US2Y': 'Rates.US2Y',
            'US5Y': 'Rates.US5Y',
            'US7Y': 'Rates.US7Y',
            'US10Y': 'Rates.US10Y',
            'US30Y': 'Rates.US30Y'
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
    
    async def fetch_pyth_rates(self) -> Dict:
        """Fetch interest rate data from Pyth Network
        
        Note: This implementation uses sample data as Pyth Rates Feeds
        are newly launched (Feb 2025) and feed IDs need to be obtained
        from https://pyth.network/developers/price-feed-ids
        
        Replace with actual Pyth Hermes API calls once feed IDs are available.
        """
        try:
            # Sample interest rate data (simulated for demonstration)
            # In production, this should query Pyth Hermes API
            # with actual feed IDs for US Treasury rates
            rates = {
                'US2Y': {'rate': 4.25, 'timestamp': int(datetime.utcnow().timestamp()), 'confidence': 0.01},
                'US5Y': {'rate': 4.15, 'timestamp': int(datetime.utcnow().timestamp()), 'confidence': 0.01},
                'US7Y': {'rate': 4.20, 'timestamp': int(datetime.utcnow().timestamp()), 'confidence': 0.01},
                'US10Y': {'rate': 4.35, 'timestamp': int(datetime.utcnow().timestamp()), 'confidence': 0.01},
                'US30Y': {'rate': 4.50, 'timestamp': int(datetime.utcnow().timestamp()), 'confidence': 0.01}
            }
            
            print(f"[Analytics] Fetched {len(rates)} interest rate benchmarks (sample data)")
            return rates
        except Exception as e:
            print(f"[Analytics] Error fetching Pyth rates: {e}")
            return {}
    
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
        """Execute YIELD rules: Monitor interest rate benchmarks from Pyth Network"""
        yield_rules = [r for r in self.active_rules if r['type'] == 'YIELD']
        if not yield_rules:
            return []
        
        print(f"[Analytics] Executing {len(yield_rules)} YIELD rules for Pyth interest rates")
        
        # Fetch all US Treasury rates from Pyth
        rates_data = await self.fetch_pyth_rates()
        
        if not rates_data:
            print("[Analytics] Failed to fetch Pyth interest rate data")
            return []
        
        print(f"[Analytics] Fetched {len(rates_data)} interest rate benchmarks from Pyth")
        
        created_triggers = []
        
        for rule in yield_rules:
            params = rule['parameters']
            min_rate = params.get('min_rate', 4.0)  # Minimum rate threshold (e.g., 4%)
            maturity_filter = params.get('maturity')  # Filter by maturity (e.g., 'US10Y')
            rate_change_threshold = params.get('rate_change_threshold')  # Not implemented yet
            
            matches = 0
            for maturity, rate_info in rates_data.items():
                if matches >= 5:
                    break
                
                rate = rate_info['rate']
                confidence = rate_info.get('confidence', 0)
                
                # Apply maturity filter if specified
                if maturity_filter and maturity_filter.upper() != maturity.upper():
                    continue
                
                # Check if rate exceeds minimum threshold
                if rate < min_rate:
                    continue
                
                # Create pool_id for deduplication
                pool_id = f"pyth-rate-{maturity}-rule-{rule['id']}"
                
                # Format maturity for display
                maturity_display = {
                    'US1M': '1-Month',
                    'US3M': '3-Month',
                    'US6M': '6-Month',
                    'US1Y': '1-Year',
                    'US2Y': '2-Year',
                    'US5Y': '5-Year',
                    'US10Y': '10-Year',
                    'US30Y': '30-Year'
                }.get(maturity, maturity)
                
                title = f"{rule['name']}: US {maturity_display} Treasury at {rate:.2f}%"
                description = f"US Treasury {maturity_display} yield benchmark: {rate:.2f}% (Pyth Network). Confidence: ±{confidence:.3f}%. Threshold: {min_rate}%"
                
                trigger_info = self.build_trigger(
                    rule=rule,
                    trigger_type='OPPORTUNITY',
                    title=title,
                    description=description,
                    pool_id=pool_id,
                    metadata={'rate': rate, 'maturity': maturity, 'confidence': confidence, 'source': 'Pyth Network'}
                )
                
                if trigger_info:
                    created_triggers.append(trigger_info)
                    matches += 1
            
            print(f"[Analytics] Rule '{rule['name']}' created {matches} triggers")
        
        return created_triggers
    
    async def execute_risk_rules(self) -> List[Dict]:
        """Execute RISK_TVL rules: Monitor for sudden interest rate spikes"""
        # Placeholder - not applicable to interest rates in the same way as TVL
        return []
    
    async def execute_liquidation_rules(self) -> List[Dict]:
        """Execute LIQUIDATION rules: Not applicable to interest rates"""
        return []
    
    async def execute_peg_rules(self) -> List[Dict]:
        """Execute PEG rules: Not applicable to interest rates"""
        return []
    
    async def execute_hack_rules(self) -> List[Dict]:
        """Execute HACK rules: Not applicable to interest rates"""
        return []
    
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
                apy=trigger_info.get('rate'),  # Using 'rate' instead of 'apy'
                tvl=None,  # Not applicable
                project=trigger_info.get('source')
            )
        except Exception as e:
            print(f"[Analytics] Error sending Telegram notification: {e}")
    
    async def scan_and_create_triggers(self):
        """Main scanning function - dispatch to all rule executors with concurrency lock"""
        if self.scan_lock.locked():
            print("[Analytics] Scan already in progress - skipping duplicate request")
            return []
        
        async with self.scan_lock:
            print("[Analytics] Starting Pyth interest rate scan...")
            
            await self.load_active_rules()
            
            if not self.active_rules:
                print("[Analytics] No active rules configured. Skipping scan.")
                return []
            
            all_triggers = []
            
            # Execute yield rules (interest rate monitoring)
            yield_triggers = await self.execute_yield_rules()
            all_triggers.extend(yield_triggers)
            
            for trigger_info in all_triggers:
                await self.notify_telegram(trigger_info)
            
            print(f"[Analytics] Total triggers created: {len(all_triggers)}")
            return all_triggers
    
    async def scan_single_rule(self, rule_id: int):
        """Scan only a specific rule"""
        async with self.scan_lock:
            print(f"[Analytics] Starting targeted Pyth scan for rule ID {rule_id}...")
            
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
                
                original_rules = self.active_rules
                all_triggers = []
                
                try:
                    self.active_rules = [rule_dict]
                    
                    if rule.trigger_type.value == 'YIELD':
                        yield_triggers = await self.execute_yield_rules()
                        all_triggers.extend(yield_triggers)
                    
                    for trigger_info in all_triggers:
                        await self.notify_telegram(trigger_info)
                    
                    print(f"[Analytics] Rule '{rule.name}' created {len(all_triggers)} triggers")
                    
                finally:
                    self.active_rules = original_rules
                
                return all_triggers
                
            finally:
                db.close()
    
    async def start_background_scanner(self, interval_minutes: int = 60):
        """Background task that runs the scanner periodically"""
        print(f"[Analytics] Pyth background scanner started (interval: {interval_minutes} minutes)")
        
        while True:
            try:
                await self.scan_and_create_triggers()
            except Exception as e:
                print(f"[Analytics] Error in background scanner: {e}")
            
            await asyncio.sleep(interval_minutes * 60)
