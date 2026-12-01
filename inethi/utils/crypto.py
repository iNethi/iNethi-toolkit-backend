"""
CryptoUtils with manual transaction building for Web3.py v7 compatibility
Works with Celo via https://forno.celo.org
"""

import json
import logging

import redis
from cryptography.fernet import Fernet
from web3 import Web3
from django.conf import settings
from datetime import datetime, timezone
from django.utils import timezone as django_timezone
from web3.types import TxReceipt

logger = logging.getLogger(__name__)

GAS_BUFFER_MULTIPLIER = 1.5  # safety margin when checking one transaction
TOPUP_TX_COUNT = 5  # wallets are topped up to cover this many transactions
GAS_PER_TX_BUDGET = 90_000  # real Krone transfers use ~73k (max seen ~150k)

_redis_client = None


def _get_redis_client():
    """Lazily create a shared Redis client."""
    global _redis_client
    if _redis_client is None:
        _redis_client = redis.Redis.from_url(settings.CELERY_BROKER_URL)
    return _redis_client


def nonce_lock(sender_address: str):
    """Lock nonce fetch and submission for a sender address."""
    client = _get_redis_client()
    return client.lock(
        f"crypto:nonce-lock:{sender_address.lower()}",
        timeout=60,
        blocking_timeout=60,
    )


# ---------------- Utility Functions ---------------- #

def convert_wei_to_celo(wei_amount):
    """Convert wei amount to celo."""
    return wei_amount / 1e18


def encrypt_private_key(private_key: str) -> str:
    """Fernet encrypt a private key."""
    fernet = Fernet(settings.WALLET_ENCRYPTION_KEY)
    return fernet.encrypt(private_key.encode()).decode()


def decrypt_private_key(encrypted_key: str) -> str:
    """Fernet decrypt a private key."""
    fernet = Fernet(settings.WALLET_ENCRYPTION_KEY)
    return fernet.decrypt(encrypted_key.encode()).decode()


def load_contract(abi_path: str, contract_address: str):
    """Load a contract from its ABI file and address."""
    with open(abi_path, "r", encoding="utf-8") as abi_file:
        contract_abi = json.load(abi_file)

    w3 = Web3(Web3.HTTPProvider(settings.BLOCKCHAIN_PROVIDER_URL))
    return w3.eth.contract(
        address=Web3.to_checksum_address(contract_address),
        abi=contract_abi
    )


# ---------------- Main Class ---------------- #
class CryptoUtils:
    """
    Utility class for blockchain interactions with manual transaction building.
    Compatible with Web3.py v7.
    """

    def __init__(
        self,
        contract_abi_path: str,
        contract_address: str,
        registry: bool = False,
        faucet: bool = False
    ):
        self.w3 = Web3(Web3.HTTPProvider(settings.BLOCKCHAIN_PROVIDER_URL))
        self.contract = load_contract(contract_abi_path, contract_address)

        if registry:
            self.registry = load_contract(
                settings.REGISTRY_ABI_FILE_PATH,
                settings.REGISTRY_ADDRESS
            )
        else:
            self.registry = None

        if faucet:
            self.faucet = load_contract(
                settings.FAUCET_ABI_FILE_PATH,
                settings.FAUCET_ADDRESS
            )
        else:
            self.faucet = None

    def create_wallet(self) -> dict:
        """Create a wallet on the blockchain."""
        logger.debug("Starting wallet creation process")
        try:
            account = self.w3.eth.account.create()
            result = {
                'private_key': account._private_key.hex(),
                'address': account.address
            }
            logger.debug(f"Wallet created: {result}")
            return result
        except Exception as e:
            logger.error(f"Error in create_wallet: {e}")
            return {}

    def complete_transaction(
        self,
        private_key: str,
        transaction: dict
    ) -> TxReceipt:
        """
        Sign, hash and get transaction receipt.
        ---
        Required fields:
        - private_key: decrypted private key to sign transaction
        - transaction: transaction to sign
        returns receipt of transaction
        """
        signed_tx = self.w3.eth.account.sign_transaction(
            transaction,
            private_key=private_key
        )
        tx_hash = self.w3.eth.send_raw_transaction(signed_tx.raw_transaction)
        # Wait for the transaction to be mined
        receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash)
        return receipt

    def estimate_gas_for_transfer(
        self,
        contract,
        from_address: str,
        to_address: str,
        token_amount: int
    ) -> int:
        """Estimate the gas required for a transfer."""
        transfer_function = contract.functions.transfer(
            Web3.to_checksum_address(to_address),
            token_amount
        )
        return transfer_function.estimate_gas(
            {'from': Web3.to_checksum_address(from_address)}
        )

    # ---------------- Token Transfers ---------------- #

    def send_to_wallet_address(
        self,
        from_address: str,
        private_key: str,
        to_address: str,
        amount: float,
        nonce: int = None,
        max_retries: int = 3
    ) -> TxReceipt:
        """Send tokens to a wallet address with nonce management and retry."""
        # Calculate token amount adjusted for decimals
        decimals = self.contract.functions.decimals().call()
        token_amount = int(amount * (10**decimals))

        # Ensure the sender can cover a batch of upcoming KRONE transfers.
        if self.registry is not None and self.faucet is not None:
            self.pre_transaction_check(
                private_key_admin=None,
                from_address=from_address,
                to_address=to_address,
                amount=amount,
            )

        attempt = 0
        logger.debug(f"send_to_wallet_address: {to_address} from {from_address} for {amount}")

        # Serialize nonce fetch + submission per sender so concurrent callers can't race on the same nonce
        with nonce_lock(from_address):
            while attempt < max_retries:
                try:
                    # Estimate gas and get current gas price
                    gas = self.estimate_gas_for_transfer(
                        self.contract,
                        from_address,
                        to_address,
                        token_amount
                    )
                    gas_price = self.w3.eth.gas_price

                    logger.debug(
                        f"transfering to {to_address} from {from_address} for {token_amount} "
                        f"with gas {gas} and gas_price {gas_price}"
                    )

                    # Get nonce if not provided
                    if nonce is None:
                        nonce_to_use = self.w3.eth.get_transaction_count(
                            Web3.to_checksum_address(from_address), 'pending'
                        )
                    else:
                        nonce_to_use = nonce

                    # Prepare and sign the transaction
                    transfer = self.contract.functions.transfer(
                        Web3.to_checksum_address(to_address), token_amount
                    )
                    tx = transfer.build_transaction({
                        'chainId': self.w3.eth.chain_id,
                        'gas': gas,
                        'gasPrice': gas_price,
                        'nonce': nonce_to_use,
                    })

                    receipt = self.complete_transaction(private_key, tx)
                    if receipt:
                        return receipt
                    else:
                        logger.error(
                            f"send_to_wallet_address: {to_address}, nonce {nonce} failed."
                        )
                        raise Exception("Transaction failed")

                except Exception as e:
                    logger.error(f"send_to_wallet_address attempt {attempt+1} failed: {e}")
                    # Check for nonce error
                    if hasattr(e, 'args') and e.args and 'nonce too low' in str(e.args[0]):
                        logger.warning(
                            "Nonce too low error detected, refetching nonce and retrying..."
                        )
                        nonce = self.w3.eth.get_transaction_count(
                            Web3.to_checksum_address(from_address), 'pending'
                        )
                        attempt += 1
                        continue
                    raise

        raise Exception("send_to_wallet_address failed after retries")

    # ---------------- Faucet ---------------- #

    def faucet_give_to(
        self,
        private_key: str,
        give_to_address: str,
        nonce: int = None,
        max_retries: int = 3
    ) -> TxReceipt:
        """
        Give tokens to an address registered in
         the account index, with nonce management and retry.
        """
        print("In faucet_give_to")
        if not self.faucet:
            raise Exception("Faucet contract not loaded")

        account = self.w3.eth.account.from_key(private_key)
        sender_address = account.address
        attempt = 0
        logger.debug(f"faucet_give_to: {give_to_address} with nonce {nonce}")
        print(
            f"Faucet giveTo started: sender={sender_address}, "
            f"recipient={give_to_address}, requested_nonce={nonce}"
        )

        # Serialize nonce fetch + submission per sender so concurrent callers can't race on the same nonce
        with nonce_lock(sender_address):
            while attempt < max_retries:
                try:
                    if nonce is None:
                        nonce_to_use = self.w3.eth.get_transaction_count(
                            Web3.to_checksum_address(sender_address), 'pending'
                        )
                    else:
                        nonce_to_use = nonce

                    gas_price = self.w3.eth.gas_price
                    chain_id = self.w3.eth.chain_id
                    sender_balance = self.w3.eth.get_balance(
                        Web3.to_checksum_address(sender_address)
                    )
                    recipient_balance = self.w3.eth.get_balance(
                        Web3.to_checksum_address(give_to_address)
                    )
                    print(
                        f"Faucet attempt {attempt + 1}: nonce={nonce_to_use}, "
                        f"gas_price={gas_price}, "
                        f"chain_id={chain_id}, "
                        f"sender_balance={convert_wei_to_celo(sender_balance):.12f} CELO, "
                        f"recipient_balance={convert_wei_to_celo(recipient_balance):.12f} CELO"
                    )
                    try:
                        active = self.account_index_check_active(give_to_address)
                        print(
                            f"Faucet recipient registry status: "
                            f"{'ACTIVE' if active else 'INACTIVE'}"
                        )
                    except Exception as registry_error:
                        print(
                            f"Faucet recipient registry check failed: "
                            f"{registry_error}"
                        )

                    try:
                        faucet_time = self.faucet_check_time(give_to_address)
                        print(f"Faucet recipient timing: {faucet_time}")
                    except Exception as faucet_time_error:
                        print(
                            f"Faucet timing check failed: {faucet_time_error}"
                        )

                    gas_estimate = self.faucet.functions.giveTo(
                        Web3.to_checksum_address(give_to_address)
                    ).estimate_gas({
                        'from': Web3.to_checksum_address(sender_address)
                    })
                    print(f"Faucet giveTo estimated gas: {gas_estimate}")

                    if nonce_to_use is None:
                        raise ValueError("Faucet transaction nonce is None")
                    if gas_price is None:
                        raise ValueError("Faucet transaction gas price is None")
                    if chain_id is None:
                        raise ValueError("Faucet transaction chain ID is None")

                    tx = self.faucet.functions.giveTo(
                        Web3.to_checksum_address(give_to_address)
                    ).build_transaction(
                        {
                            'from': Web3.to_checksum_address(sender_address),
                            'nonce': nonce_to_use,
                            'gas': gas_estimate,
                            'gasPrice': gas_price,
                            'chainId': chain_id,
                        }
                    )
                    print(
                        "Faucet transaction ready to sign: "
                        f"from={tx.get('from')}, to={tx.get('to')}, "
                        f"nonce={tx.get('nonce')}, gas={tx.get('gas')}, "
                        f"gasPrice={tx.get('gasPrice')}, chainId={tx.get('chainId')}, "
                        f"data_present={bool(tx.get('data'))}"
                    )

                    receipt = self.complete_transaction(private_key, tx)
                    print(
                        f"Faucet giveTo transaction mined: "
                        f"status={receipt.status}, "
                        f"transaction_hash={receipt.transactionHash.hex()}"
                    )
                    if receipt:
                        return receipt
                    else:
                        logger.error(
                            f"faucet_give_to: {give_to_address}, nonce {nonce} failed."
                        )
                        raise Exception("Transaction failed")

                except Exception as e:
                    logger.error(f"faucet_give_to attempt {attempt+1} failed: {e}")
                    print(
                        f"Faucet giveTo attempt {attempt + 1} failed: "
                        f"type={type(e).__name__}, error={e}"
                    )
                    # Check for nonce error
                    if hasattr(e, 'args') and e.args and 'nonce too low' in str(e.args[0]):
                        logger.warning(
                            "Nonce too low error detected, refetching nonce and retrying..."
                        )
                        nonce = self.w3.eth.get_transaction_count(
                            Web3.to_checksum_address(sender_address), 'pending'
                        )
                        attempt += 1
                        continue
                    raise

        raise Exception("faucet_give_to failed after retries")

    def faucet_gimme(self, private_key: str, address: str) -> dict:
        """Call the gimme function for an account from the faucet"""
        if not self.faucet:
            raise Exception("Faucet contract not loaded")

        raw_balance = self.w3.eth.get_balance(Web3.to_checksum_address(address))
        balance = convert_wei_to_celo(raw_balance)

        faucet_thresh = self.faucet_balance_threshold(address)

        # do not proceed if they cannot request because current balance
        if balance > faucet_thresh:
            print('Your balance is too high')
            return {
                'balance': balance,
                'threshold': faucet_thresh,
                'faucet_thresh': True,
                'amount': -1,
                'success': False,
                'time_check': False,
                'time': -1
            }

        # do not proceed if they cannot request because of time
        time_check = self.faucet_check_time(address)
        if not time_check['is_older']:
            return {
                'balance': balance,
                'threshold': faucet_thresh,
                'amount': -1,
                'success': False,
                'time_check': True,
                'time': time_check['time_stamp'],
            }

        nonce = self.w3.eth.get_transaction_count(Web3.to_checksum_address(address))
        gas_price = self.w3.eth.gas_price

        gas_estimate = self.faucet.functions.gimme().estimate_gas({
            'from': Web3.to_checksum_address(address),
        })

        tx = self.faucet.functions.gimme().build_transaction({
            'from': Web3.to_checksum_address(address),
            'nonce': nonce,
            'gas': gas_estimate,
            'gasPrice': gas_price,
            'chainId': self.w3.eth.chain_id,
        })

        # Sign the transaction
        signed_tx = self.w3.eth.account.sign_transaction(
            tx,
            private_key=private_key
        )

        tx_hash = self.w3.eth.send_raw_transaction(signed_tx.raw_transaction)

        # Wait for the transaction to be mined
        receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash)
        try:
            give_event = self.faucet.events.Give().process_receipt(receipt)
            for event in give_event:
                amount = event['args']['_amount']
                return {
                    'balance': balance,
                    'threshold': faucet_thresh,
                    'amount': convert_wei_to_celo(amount),
                    'success': True,
                    'time_check': True,
                    'time': time_check['time_stamp'],
                }
        except Exception as e:
            print(f'Error processing events: {e}')

        return {
            'balance': balance,
            'threshold': faucet_thresh,
            'amount': -1,
            'success': False,
            'time_check': False,
            'time': -1
        }

    def faucet_check_time(self, address_to_check: str) -> dict:
        """Check if an address can receive funds at this time"""
        if not self.faucet:
            raise Exception("Faucet contract not loaded")

        next_time = self.faucet.functions.nextTime(
            _subject=address_to_check
        ).call({'from': address_to_check})

        aware_utc_dt = datetime.fromtimestamp(next_time, tz=timezone.utc)
        now = django_timezone.localtime(django_timezone.now())
        local_dt = django_timezone.localtime(aware_utc_dt)
        is_older = local_dt <= now
        return {
            'is_older': is_older,
            'time_stamp': str(local_dt),
        }

    def faucet_balance_threshold(self, address: str) -> float:
        """Check what the threshold amount is for a faucet"""
        if not self.faucet:
            raise Exception("Faucet contract not loaded")

        try:
            balance_threshold = self.faucet.functions.nextBalance(
                _subject=Web3.to_checksum_address(address)
            ).call({'from': Web3.to_checksum_address(address)})
            celo_amount = convert_wei_to_celo(balance_threshold)
            return celo_amount
        except Exception as e:
            logger.error(f'Error calling nextBalance: {e}')
            return 0.0

    # ---------------- Registry ---------------- #

    def registry_add(
        self, private_key, address_to_add, nonce=None, max_retries=3
    ):
        """
        Add an address to a registry using the private key
        of the contract owner, with nonce management and retry.
        """
        if self.registry is None:
            raise Exception("Registry contract not loaded.")

        account = self.w3.eth.account.from_key(private_key)
        sender_address = account.address
        attempt = 0

        # Serialize nonce fetch + submission per sender so concurrent callers can't race on the same nonce
        with nonce_lock(sender_address):
            while attempt < max_retries:
                try:
                    if nonce is None:
                        nonce_to_use = self.w3.eth.get_transaction_count(
                            Web3.to_checksum_address(sender_address), 'pending'
                        )
                    else:
                        nonce_to_use = nonce

                    gas_price = self.w3.eth.gas_price
                    gas_estimate = self.registry.functions.add(
                        Web3.to_checksum_address(address_to_add)
                    ).estimate_gas({
                        'from': Web3.to_checksum_address(sender_address)
                    })

                    logger.debug(
                        f"registry_add: {address_to_add}, gas {gas_estimate}"
                    )

                    tx = self.registry.functions.add(
                        Web3.to_checksum_address(address_to_add)
                    ).build_transaction(
                        {
                            'from': Web3.to_checksum_address(sender_address),
                            'nonce': nonce_to_use,
                            'gas': gas_estimate,
                            'gasPrice': gas_price,
                            'chainId': self.w3.eth.chain_id,
                        }
                    )

                    receipt = self.complete_transaction(private_key, tx)
                    if receipt:
                        print(
                            f"Registry add mined for {address_to_add}: "
                            f"status={receipt.status}, "
                            f"transaction_hash={receipt.transactionHash.hex()}"
                        )
                        return receipt
                    else:
                        raise Exception("Transaction failed")

                except Exception as e:
                    logger.error(f"registry_add attempt {attempt+1} failed: {e}")
                    # Check for nonce error
                    if hasattr(e, 'args') and e.args and 'nonce too low' in str(e.args[0]):
                        logger.warning(
                            "Nonce too low error detected, refetching nonce and retrying..."
                        )
                        nonce = self.w3.eth.get_transaction_count(
                            Web3.to_checksum_address(sender_address), 'pending'
                        )
                        attempt += 1
                        continue
                    raise

        raise Exception("registry_add failed after retries")

    def account_index_check_active(self, address_to_check: str) -> bool:
        """Check if an address is active on the account index."""
        if self.registry is None:
            raise Exception("Registry contract not loaded.")

        active = self.registry.functions.isActive(
            Web3.to_checksum_address(address_to_check)
        ).call()
        return active

    # ---------------- Balances ---------------- #

    def balance_of(self, address: str) -> float:
        """Get token balance for an address."""
        try:
            balance = self.contract.functions.balanceOf(
                Web3.to_checksum_address(address)
            ).call()
            decimals = self.contract.functions.decimals().call()
            return balance / (10 ** decimals)
        except Exception as e:
            logger.error(f"Error getting balance: {e}")
            return 0.0

    def balance_of_celo(self, address: str) -> float:
        """Get CELO balance for an address."""
        try:
            balance = self.w3.eth.get_balance(Web3.to_checksum_address(address))
            return self.w3.from_wei(balance, 'ether')
        except Exception as e:
            logger.error(f"Error getting CELO balance: {e}")
            return 0.0

    def check_gas_status(self, from_address: str, gas_amount: int) -> bool:
        """Check if address has enough gas for transaction."""
        try:
            balance = self.w3.eth.get_balance(Web3.to_checksum_address(from_address))
            gas_price = self.w3.eth.gas_price
            required_gas = int(gas_amount * gas_price * GAS_BUFFER_MULTIPLIER)
            return balance >= required_gas
        except Exception as e:
            logger.error(f"Error checking gas status: {e}")
            return False

    # ---------------- Gas Top-ups ---------------- #

    def gas_target_wei(self) -> int:
        """Native balance (wei) that covers TOPUP_TX_COUNT transactions."""
        return int(TOPUP_TX_COUNT * GAS_PER_TX_BUDGET * self.w3.eth.gas_price)

    def send_native_gas(
        self,
        private_key_admin: str,
        to_address: str,
        amount_wei: int
    ) -> TxReceipt:
        """Send native CELO directly from the admin wallet."""
        admin = self.w3.eth.account.from_key(private_key_admin).address
        with nonce_lock(admin):
            tx = {
                'from': admin,
                'to': Web3.to_checksum_address(to_address),
                'value': amount_wei,
                'nonce': self.w3.eth.get_transaction_count(admin, 'pending'),
                'gas': 21000,
                'gasPrice': self.w3.eth.gas_price,
                'chainId': self.w3.eth.chain_id,
            }
            return self.complete_transaction(private_key_admin, tx)

    def top_up_to_target(self, private_key_admin: str, address: str) -> None:
        """Send any shortfall to gas_target_wei from the admin wallet."""
        balance = self.w3.eth.get_balance(Web3.to_checksum_address(address))
        shortfall = self.gas_target_wei() - balance
        if shortfall > 0:
            logger.info(f"Direct gas top-up of {shortfall} wei to {address}")
            self.send_native_gas(private_key_admin, address, int(shortfall))

    def ensure_gas(self, private_key_admin: str, address: str) -> None:
        """
        Top the wallet up to gas_target_wei. The faucet is tried first
        (one drip per period); any shortfall is then sent directly.
        """
        if self.faucet:
            try:
                if not self.account_index_check_active(address):
                    self.registry_add(private_key_admin, address)
                self.faucet_give_to(private_key_admin, address)
            except Exception as e:
                logger.warning(f"Faucet top-up failed for {address}: {e}")
        self.top_up_to_target(private_key_admin, address)

    # ---------------- Pre-Transaction Checks ---------------- #

    def pre_transaction_check(
        self,
        from_address: str,
        to_address: str,
        amount: float,
        private_key_admin: str = None
    ) -> bool:
        """Check if transaction will be successful. Rectify if not."""
        decimals = self.contract.functions.decimals().call()
        token_amount = int(amount * (10 ** decimals))

        # Estimate gas and get current gas price
        gas = self.estimate_gas_for_transfer(
            self.contract,
            from_address,
            to_address,
            token_amount
        )
        print(
            f"Estimated gas for KRONE transfer "
            f"{from_address} -> {to_address}: {gas}"
        )

        # ensure wallet has enough gas
        gas_status = self.check_gas_status(from_address, gas)
        print(
            f"Gas status for {from_address}: "
            f"{'ENOUGH' if gas_status else 'NOT ENOUGH'}"
        )
        # there is not enough gas to transact
        if not gas_status:
            if private_key_admin is None:
                from core.models import Wallet

                faucet_admin = Wallet.objects.get(
                    address=settings.FAUCET_ADMIN_WALLET_ADDRESS
                )
                private_key_admin = decrypt_private_key(
                    faucet_admin.private_key
                )
                print("Loaded faucet admin key for gas refill")

            print(f"Gas is too low for {from_address}; topping up")
            self.ensure_gas(private_key_admin, from_address)
        # if no error is raised return true
        return True
