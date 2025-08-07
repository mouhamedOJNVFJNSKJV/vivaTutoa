"""
Utilitaires pour la gestion du système de réputation et d'insignes BLIZZ
"""

from django.contrib.auth.models import User
from .models import UserRating, UserReputation, Transaction
from django.db.models import Count, Q
from django.utils import timezone
from .badge_config import get_seller_badge, SELLER_BADGES


def get_or_create_reputation(user):
    """Récupère ou crée la réputation d'un utilisateur"""
    reputation, created = UserReputation.objects.get_or_create(user=user)
    if created:
        # Calculer les statistiques initiales si c'est un nouvel utilisateur
        update_user_reputation(user)
    return reputation


def create_transaction_rating(user, transaction, rating_type, outcome, notes=None):
    """Crée une évaluation pour une transaction"""
    rating, created = UserRating.objects.get_or_create(
        user=user,
        transaction=transaction,
        rating_type=rating_type,
        defaults={
            'outcome': outcome,
            'notes': notes
        }
    )
    
    if not created:
        # Mettre à jour l'évaluation existante
        rating.outcome = outcome
        rating.notes = notes
        rating.save()
    
    # Mettre à jour la réputation de l'utilisateur
    update_user_reputation(user)
    
    return rating


def update_user_reputation(user):
    """Met à jour complètement la réputation d'un utilisateur"""
    reputation = get_or_create_reputation(user)
    
    # Calculer les statistiques vendeur
    seller_ratings = UserRating.objects.filter(user=user, rating_type='seller')
    reputation.seller_total_transactions = seller_ratings.count()
    reputation.seller_successful_transactions = seller_ratings.filter(outcome='success').count()
    reputation.seller_failed_transactions = seller_ratings.filter(outcome='failed').count()
    reputation.seller_fraudulent_transactions = seller_ratings.filter(outcome='fraudulent').count()
    
    # Calculer les statistiques acheteur
    buyer_ratings = UserRating.objects.filter(user=user, rating_type='buyer')
    reputation.buyer_total_transactions = buyer_ratings.count()
    reputation.buyer_successful_transactions = buyer_ratings.filter(outcome='success').count()
    reputation.buyer_failed_transactions = buyer_ratings.filter(outcome='failed').count()
    reputation.buyer_disputed_transactions = buyer_ratings.filter(outcome='disputed').count()
    
    # Mettre à jour les scores et badges
    reputation.update_reputation()
    
    return reputation


def evaluate_transaction_completion(transaction, buyer_confirms=True, seller_confirms=True, is_fraudulent=False):
    """
    Évalue une transaction terminée et met à jour les réputations
    
    Args:
        transaction: L'objet Transaction
        buyer_confirms: L'acheteur confirme que tout va bien
        seller_confirms: Le vendeur confirme que tout va bien
        is_fraudulent: La transaction est marquée comme frauduleuse
    """
    
    # Déterminer les résultats pour le vendeur
    if is_fraudulent:
        seller_outcome = 'fraudulent'
    elif buyer_confirms and seller_confirms:
        seller_outcome = 'success'
    else:
        seller_outcome = 'failed'
    
    # Déterminer les résultats pour l'acheteur
    if is_fraudulent and not buyer_confirms:
        buyer_outcome = 'success'  # L'acheteur a correctement identifié la fraude
    elif buyer_confirms and seller_confirms:
        buyer_outcome = 'success'
    elif not buyer_confirms and not is_fraudulent:
        buyer_outcome = 'disputed'  # Litige abusif
    else:
        buyer_outcome = 'failed'
    
    # Créer les évaluations
    create_transaction_rating(
        user=transaction.seller,
        transaction=transaction,
        rating_type='seller',
        outcome=seller_outcome,
        notes=f"Transaction {transaction.id} - Confirmations: Acheteur={buyer_confirms}, Vendeur={seller_confirms}"
    )
    
    create_transaction_rating(
        user=transaction.buyer,
        transaction=transaction,
        rating_type='buyer',
        outcome=buyer_outcome,
        notes=f"Transaction {transaction.id} - Confirmations: Acheteur={buyer_confirms}, Vendeur={seller_confirms}"
    )


def get_user_reputation_summary(user):
    """
    Retourne un résumé de réputation simplifié - Focus vendeurs uniquement + compteur achats échoués
    Utilise le nouveau système de badges avec insignes IA
    """
    reputation = get_or_create_reputation(user)
    
    # Calculer le badge vendeur avec le nouveau système
    seller_badge = None
    seller_score = 0
    
    if reputation.seller_total_transactions > 0:
        # Nouveau calcul avec facteur de confiance basé sur le volume
        base_score = (reputation.seller_successful_transactions / reputation.seller_total_transactions) * 100
        
        # Facteur de confiance : atteint 100% à partir de 10 ventes
        confidence_threshold = 10
        confidence_factor = min(reputation.seller_total_transactions / confidence_threshold, 1.0)
        
        # Score final pondéré par le volume
        volume_adjusted_score = base_score * confidence_factor
        
        # Déterminer le badge potentiel et appliquer son facteur de pondération
        potential_badge = get_seller_badge(volume_adjusted_score)
        badge_factor = potential_badge.get('factor', 1.0) if potential_badge else 1.0
        
        # Score final avec facteur de niveau (pour être Maître Vendeur à 96%)
        seller_score = volume_adjusted_score * badge_factor
        
        # Utiliser le nouveau système de badges avec insignes IA
        seller_badge = get_seller_badge(seller_score)
    else:
        # Même pour les utilisateurs sans transactions, donner le badge bronze par défaut
        seller_badge = get_seller_badge(0)
    
    # Compter les achats échoués (pour affichage simple)
    failed_purchases_count = reputation.buyer_failed_transactions + reputation.buyer_disputed_transactions
    
    return {
        'seller': {
            'total_transactions': reputation.seller_total_transactions,
            'successful_transactions': reputation.seller_successful_transactions,
            'failed_transactions': reputation.seller_failed_transactions,
            'fraudulent_transactions': reputation.seller_fraudulent_transactions,
            'score': seller_score,
            'badge': seller_badge
        },
        'buyer': {
            'failed_purchases_count': failed_purchases_count,  # Seule métrique acheteur affichée
            'total_transactions': reputation.buyer_total_transactions,
            'successful_transactions': reputation.buyer_successful_transactions,
            'failed_transactions': reputation.buyer_failed_transactions,
            'disputed_transactions': reputation.buyer_disputed_transactions,
            'score': 0,  # Plus de score acheteur
            'badge': None  # Plus de badge acheteur
        }
    }


def get_user_reputation_summary_legacy(user):
    """
    Ancienne version avec badges acheteurs (gardée pour compatibilité)
    """
    reputation = get_or_create_reputation(user)
    
    # Calculer les badges
    seller_badge = None
    buyer_badge = None
    
    if reputation.seller_total_transactions > 0:
        seller_score = (reputation.seller_successful_transactions / reputation.seller_total_transactions) * 100
        seller_badge = get_seller_badge(seller_score)
    
    if reputation.buyer_total_transactions > 0:
        buyer_score = (reputation.buyer_successful_transactions / reputation.buyer_total_transactions) * 100
        # Déterminer le badge acheteur (legacy)
        if buyer_score >= 95:
            buyer_badge = {'name': '👑 Acheteur VIP', 'emoji': '👑', 'color': '#6C5CE7'}
        elif buyer_score >= 85:
            buyer_badge = {'name': '⭐ Acheteur Premium', 'emoji': '⭐', 'color': '#FF9500'}
        elif buyer_score >= 70:
            buyer_badge = {'name': '🎯 Acheteur Fiable', 'emoji': '🎯', 'color': '#007AFF'}
        else:
            buyer_badge = {'name': '🛒 Acheteur Novice', 'emoji': '🛒', 'color': '#8E8E93'}
    
    return {
        'seller': {
            'total_transactions': reputation.seller_total_transactions,
            'successful_transactions': reputation.seller_successful_transactions,
            'failed_transactions': reputation.seller_failed_transactions,
            'fraudulent_transactions': reputation.seller_fraudulent_transactions,
            'score': (reputation.seller_successful_transactions / reputation.seller_total_transactions) * 100 if reputation.seller_total_transactions > 0 else 0,
            'badge': seller_badge
        },
        'buyer': {
            'total_transactions': reputation.buyer_total_transactions,
            'successful_transactions': reputation.buyer_successful_transactions,
            'failed_transactions': reputation.buyer_failed_transactions,
            'disputed_transactions': reputation.buyer_disputed_transactions,
            'score': (reputation.buyer_successful_transactions / reputation.buyer_total_transactions) * 100 if reputation.buyer_total_transactions > 0 else 0,
            'badge': buyer_badge
        }
    }


def get_top_sellers(limit=10):
    """Retourne les meilleurs vendeurs"""
    return UserReputation.objects.filter(
        seller_total_transactions__gt=0
    ).order_by('-seller_score', '-seller_total_transactions')[:limit]


def get_top_buyers(limit=10):
    """Retourne les meilleurs acheteurs"""
    return UserReputation.objects.filter(
        buyer_total_transactions__gt=0
    ).order_by('-buyer_score', '-buyer_total_transactions')[:limit]


def simulate_transaction_outcome(transaction, outcome_type='success'):
    """
    Fonction utilitaire pour simuler différents résultats de transaction
    Utile pour les tests et la démonstration
    """
    outcomes = {
        'success': (True, True, False),
        'seller_fraud': (False, True, True),
        'buyer_dispute': (False, True, False),
        'mutual_problem': (False, False, False),
    }
    
    buyer_confirms, seller_confirms, is_fraudulent = outcomes.get(outcome_type, (True, True, False))
    evaluate_transaction_completion(transaction, buyer_confirms, seller_confirms, is_fraudulent)


def initialize_existing_users_reputation():
    """
    Initialise la réputation pour tous les utilisateurs existants
    À exécuter une seule fois lors du déploiement du système
    """
    users_count = 0
    for user in User.objects.all():
        reputation = get_or_create_reputation(user)
        users_count += 1
    
    return f"Réputation initialisée pour {users_count} utilisateurs"
