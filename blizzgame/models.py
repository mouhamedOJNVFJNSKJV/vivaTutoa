from datetime import datetime, timedelta
import uuid
from decimal import Decimal
from django.db import models
from django.contrib.auth import get_user_model
from django.forms import CharField
from django.core.validators import MaxValueValidator
from django.contrib.auth.models import User
from django.utils import timezone

User = get_user_model() #utilisée pour obtenir le modèle d'utilisateur actuellement actif

class Profile(models.Model):
		user = models.OneToOneField(User, on_delete=models.CASCADE)
		id_user = models.IntegerField()
		bio = models.TextField(blank=True)
		profileimg = models.ImageField(
				upload_to='profile_images',
				default='default_profile.png',
				null=True,
				blank=True
		)
		banner = models.ImageField(
				upload_to='banner_images',
				default='default_banner.png',
				null=True,
				blank=True
		)
		location = models.CharField(max_length=100, blank=True)
		
		def __str__(self):
				return self.user.username
		

class Post(models.Model):
	# Choix des types de jeux
	GAME_CHOICES = [
		('FreeFire', 'FreeFire'),
		('PUBG', 'PUBG Mobile'),
		('COD', 'Call of Duty Mobile'),
		('efootball', 'eFootball Mobile'),
		('fc25', 'FC25 Mobile'),
		('bloodstrike', 'Bloodstrike'),
		('other', 'Autre'),
	]
	
	id = models.UUIDField(primary_key=True, default=uuid.uuid4)#it's for not having a default id like 0 or 1 but an id with long characters and random numbers	
	user = models.CharField(max_length=100)
	title = models.CharField(max_length=200, default="sans nom")
	banner = models.ImageField(upload_to='post_banners', default= 'def_img.png')  # Bannière séparée
	caption = models.TextField(max_length=200, blank=True)
	created_at = models.DateTimeField(default=timezone.now)
	email = models.EmailField(max_length=254, default="sans email")
	password = models.CharField(max_length=254, default="sans password")
	author = models.ForeignKey(User, on_delete=models.CASCADE , null=True)
	no_of_likes = models.IntegerField(default=0)
	price = models.DecimalField(
		max_digits=10, 
		decimal_places=2, 
		validators=[MaxValueValidator(999999.99)],
		default=0.00
	)
	game_type = models.CharField(max_length=50, choices=GAME_CHOICES, default='other')
	custom_game_name = models.CharField(max_length=100, blank=True, null=True)  # Pour les jeux personnalisés
	coins = models.CharField(max_length=100, default='')  # Nombre de pièces/coins (UC, V-Bucks, etc.)
	level = models.CharField(max_length=50, default='')  # Niveau du compte (peut être un entier ou une chaîne)
	is_sold = models.BooleanField(default=False)  # Pour marquer si le compte a été vendu
	is_verified = models.BooleanField(default=False)  # Pour marquer si le compte a été vérifié
		
	def __str__(self):
		return self.user
	
	def get_game_display_name(self):
		"""Retourne le nom d'affichage du jeu"""
		if self.game_type == 'other' and self.custom_game_name:
			return self.custom_game_name
		else:
			return dict(self.GAME_CHOICES).get(self.game_type, 'Autre')
	
	@property
	def main_image(self):
		"""Retourne la bannière ou la première image du post"""
		if self.banner and self.banner.name != 'def_img.png':
			return self.banner
		elif self.images.exists():
			return self.images.first().image
		else:
			return None
	
	@property
	def has_banner(self):
		"""Vérifie si le post a une bannière valide"""
		return self.banner and self.banner.name != 'def_img.png'
	
	@property
	def time_since_created(self):
		"""Retourne le temps écoulé depuis la création du post"""
		now = timezone.now()
		diff = now - self.created_at
		
		if diff.days > 365:
			years = diff.days // 365
			if years == 1:
				return "1 an"
			else:
				return f"{years} ans"
		elif diff.days > 30:
			months = diff.days // 30
			if months == 1:
				return "1 mois"
			else:
				return f"{months} mois"
		elif diff.days > 7:
			weeks = diff.days // 7
			if weeks == 1:
				return "1 semaine"
			else:
				return f"{weeks} semaines"
		elif diff.days > 0:
			if diff.days == 1:
				return "1 jour"
			else:
				return f"{diff.days} jours"
		elif diff.seconds > 3600:
			hours = diff.seconds // 3600
			if hours == 1:
				return "1 heure"
			else:
				return f"{hours} heures"
		elif diff.seconds > 60:
			minutes = diff.seconds // 60
			if minutes == 1:
				return "1 minute"
			else:
				return f"{minutes} minutes"
		else:
			return "maintenant"
	
	@property
	def is_in_transaction(self):
		"""Vérifie si le post est en cours de transaction"""
		return self.transactions.filter(status__in=['pending', 'processing']).exists()


class PostImage(models.Model):
	post = models.ForeignKey(Post, related_name='images', on_delete=models.CASCADE)
	image = models.ImageField(upload_to='post_images')
	order = models.PositiveIntegerField(default=0)  # Pour maintenir l'ordre des images

	class Meta:
		ordering = ['order']
		constraints = [
			models.UniqueConstraint (
				fields=['post', 'order'],
				name='unique_image_order'
			),
			# Limite le nombre d'images par post à 10
			models.CheckConstraint(
				check=models.Q(order__lt=10),
				name='max_images_per_post'
			)
		]

class PostVideo(models.Model):
    post = models.ForeignKey(Post, related_name='videos', on_delete=models.CASCADE)
    video = models.FileField(upload_to='post_videos/') 

class Transaction(models.Model):
    STATUS_CHOICES = (
        ('pending', 'En attente'),
        ('processing', 'En cours'),
        ('completed', 'Terminée'),
        ('cancelled', 'Annulée'),
        ('disputed', 'Litigieuse'),
        ('refunded', 'Remboursée'),
    )
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='transactions')
    buyer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='purchases')
    seller = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sales')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    # Période de sécurité de 24h
    security_period_end = models.DateTimeField(null=True, blank=True)
    
    # Champs pour la vérification du compte
    account_verified_before = models.BooleanField(default=False)
    account_verified_after = models.BooleanField(default=False)
    
    def save(self, *args, **kwargs):
        # Si c'est une nouvelle transaction, définir la période de sécurité
        if not self.pk and not self.security_period_end:
            self.security_period_end = timezone.now() + timedelta(hours=24)
        super().save(*args, **kwargs)
    
    def is_in_security_period(self):
        if self.security_period_end is None:
            return False
        return timezone.now() < self.security_period_end
    
    def __str__(self):
        return f"Transaction {self.id} - {self.status}"

class Chat(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    transaction = models.OneToOneField(Transaction, on_delete=models.CASCADE, related_name='chat')
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"Chat pour transaction {self.transaction.id}"

class Message(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    chat = models.ForeignKey(Chat, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_messages')
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)
    
    class Meta:
        ordering = ['created_at']
    
    def __str__(self):
        return f"Message de {self.sender.username} à {self.created_at.strftime('%H:%M:%S')}"


class Notification(models.Model):
    TYPE_CHOICES = (
        ('purchase_intent', 'Intention d\'achat'),
        ('new_message', 'Nouveau message'),
        ('transaction_update', 'Mise à jour de transaction'),
        ('system', 'Notification système'),
    )
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    transaction = models.ForeignKey(Transaction, on_delete=models.CASCADE, related_name='notifications', null=True, blank=True)
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name='notifications', null=True, blank=True)
    type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    title = models.CharField(max_length=100)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.type} pour {self.user.username} à {self.created_at.strftime('%d/%m/%Y %H:%M')}"


# Modèles CinetPay
class CinetPayTransaction(models.Model):
    STATUS_CHOICES = (
        ('pending_payment', 'Paiement en attente'),
        ('payment_received', 'Paiement reçu'),
        ('in_escrow', 'En séquestre'),
        ('escrow_released', 'Séquestre libéré'),
        ('escrow_refunded', 'Séquestre remboursé'),
        ('completed', 'Terminé'),
        ('failed', 'Échoué'),
        ('cancelled', 'Annulé'),
    )
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    transaction = models.OneToOneField(Transaction, on_delete=models.CASCADE, related_name='cinetpay_transaction')
    
    # Données client (acheteur)
    customer_id = models.CharField(max_length=100)
    customer_name = models.CharField(max_length=100)
    customer_surname = models.CharField(max_length=100)
    customer_phone_number = models.CharField(max_length=20)
    customer_email = models.EmailField()
    customer_address = models.CharField(max_length=200)
    customer_city = models.CharField(max_length=100)
    customer_country = models.CharField(max_length=2)  # Code ISO pays
    customer_state = models.CharField(max_length=2)
    customer_zip_code = models.CharField(max_length=10)
    
    # Données vendeur
    seller_phone_number = models.CharField(max_length=20)
    seller_country = models.CharField(max_length=2)
    seller_operator = models.CharField(max_length=50)  # Orange Money, MTN, etc.
    
    # Montants
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, default='XOF')  # XOF, XAF, GNF, USD
    platform_commission = models.DecimalField(max_digits=10, decimal_places=2)  # 10%
    seller_amount = models.DecimalField(max_digits=10, decimal_places=2)  # 90%
    
    # Statuts
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending_payment')
    
    # Données CinetPay
    cinetpay_transaction_id = models.CharField(max_length=100, unique=True)
    payment_url = models.URLField(blank=True, null=True)
    payment_token = models.CharField(max_length=255, blank=True, null=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    payment_received_at = models.DateTimeField(blank=True, null=True)
    escrow_released_at = models.DateTimeField(blank=True, null=True)
    
    def __str__(self):
        return f"CinetPay Transaction {self.cinetpay_transaction_id} - {self.status}"
    
    def save(self, *args, **kwargs):
        # Calculer automatiquement les montants si pas encore définis
        if not self.platform_commission and not self.seller_amount:
            from decimal import Decimal
            self.platform_commission = self.amount * Decimal('0.10')  # 10% commission
            self.seller_amount = self.amount * Decimal('0.90')  # 90% pour le vendeur
        super().save(*args, **kwargs)


class EscrowTransaction(models.Model):
    STATUS_CHOICES = (
        ('in_escrow', 'En séquestre'),
        ('released', 'Libéré'),
        ('refunded', 'Remboursé'),
    )
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    cinetpay_transaction = models.OneToOneField(CinetPayTransaction, on_delete=models.CASCADE, related_name='escrow')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='in_escrow')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, default='XOF')
    created_at = models.DateTimeField(auto_now_add=True)
    released_at = models.DateTimeField(blank=True, null=True)
    
    def __str__(self):
        return f"Escrow {self.id} - {self.status}"


class SellerPaymentInfo(models.Model):
    """
    Informations de paiement du vendeur pour recevoir son argent
    """
    PAYMENT_METHOD_CHOICES = (
        ('mobile_money', 'Mobile Money'),
        ('bank_transfer', 'Virement Bancaire'),
        ('card', 'Carte Bancaire'),
    )
    
    OPERATOR_CHOICES = (
        ('orange_money', 'Orange Money'),
        ('mtn_momo', 'MTN Mobile Money'),
        ('moov_money', 'Moov Money'),
        ('wave', 'Wave'),
        ('free_money', 'Free Money'),
        ('emoney', 'E-Money'),
        ('airtel_money', 'Airtel Money'),
    )
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='payment_info')
    
    # Méthode de paiement préférée
    preferred_payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES, default='mobile_money')
    
    # Informations Mobile Money
    phone_number = models.CharField(max_length=20, blank=True, null=True)
    operator = models.CharField(max_length=20, choices=OPERATOR_CHOICES, blank=True, null=True)
    country = models.CharField(max_length=2, default='SN')  # Code ISO pays
    
    # Informations Bancaires (optionnel)
    bank_name = models.CharField(max_length=100, blank=True, null=True)
    account_number = models.CharField(max_length=50, blank=True, null=True)
    account_holder_name = models.CharField(max_length=100, blank=True, null=True)
    swift_code = models.CharField(max_length=20, blank=True, null=True)
    iban = models.CharField(max_length=50, blank=True, null=True)
    
    # Informations Carte (optionnel)
    card_number = models.CharField(max_length=20, blank=True, null=True)
    card_holder_name = models.CharField(max_length=100, blank=True, null=True)
    
    # Statut de vérification
    is_verified = models.BooleanField(default=False)
    verified_at = models.DateTimeField(blank=True, null=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"Paiement {self.user.username} - {self.get_preferred_payment_method_display()}"
    
    def get_payment_display(self):
        """Retourne les informations de paiement formatées"""
        if self.preferred_payment_method == 'mobile_money':
            return f"{self.get_operator_display()} - {self.phone_number}"
        elif self.preferred_payment_method == 'bank_transfer':
            return f"{self.bank_name} - {self.account_number}"
        elif self.preferred_payment_method == 'card':
            return f"Carte - {self.card_holder_name}"
        return "Non configuré"


class PayoutRequest(models.Model):
    STATUS_CHOICES = (
        ('pending', 'En attente'),
        ('processing', 'En cours'),
        ('completed', 'Terminé'),
        ('failed', 'Échoué'),
    )
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    escrow_transaction = models.ForeignKey(EscrowTransaction, on_delete=models.CASCADE, related_name='payout_requests')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, default='XOF')
    recipient_phone = models.CharField(max_length=20)
    recipient_country = models.CharField(max_length=2)
    recipient_operator = models.CharField(max_length=50)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    cinetpay_payout_id = models.CharField(max_length=100, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(blank=True, null=True)
    
    def __str__(self):
        return f"Payout {self.id} - {self.amount} {self.currency} - {self.status}"


# Modèles pour le système de notation et d'insignes
class UserRating(models.Model):
    """Modèle pour stocker les évaluations des utilisateurs"""
    RATING_TYPE_CHOICES = (
        ('seller', 'Vendeur'),
        ('buyer', 'Acheteur'),
    )
    
    OUTCOME_CHOICES = (
        ('success', 'Réussi'),
        ('failed', 'Échoué'),
        ('disputed', 'Litigieux'),
        ('fraudulent', 'Frauduleux'),
    )
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='ratings')
    transaction = models.ForeignKey(Transaction, on_delete=models.CASCADE, related_name='ratings')
    rating_type = models.CharField(max_length=10, choices=RATING_TYPE_CHOICES)
    outcome = models.CharField(max_length=15, choices=OUTCOME_CHOICES)
    notes = models.TextField(blank=True, null=True)  # Notes optionnelles sur l'évaluation
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ('user', 'transaction', 'rating_type')
    
    def __str__(self):
        return f"{self.user.username} - {self.rating_type} - {self.outcome}"


class UserReputation(models.Model):
    """Modèle pour stocker la réputation calculée des utilisateurs"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='reputation')
    
    # Statistiques vendeur
    seller_total_transactions = models.IntegerField(default=0)
    seller_successful_transactions = models.IntegerField(default=0)
    seller_failed_transactions = models.IntegerField(default=0)
    seller_fraudulent_transactions = models.IntegerField(default=0)
    seller_score = models.DecimalField(max_digits=5, decimal_places=2, default=0.00)  # Score sur 100
    seller_badge = models.CharField(max_length=50, default='novice')
    
    # Statistiques acheteur
    buyer_total_transactions = models.IntegerField(default=0)
    buyer_successful_transactions = models.IntegerField(default=0)
    buyer_failed_transactions = models.IntegerField(default=0)
    buyer_disputed_transactions = models.IntegerField(default=0)
    buyer_score = models.DecimalField(max_digits=5, decimal_places=2, default=0.00)  # Score sur 100
    buyer_badge = models.CharField(max_length=50, default='novice')
    
    # Métadonnées
    last_updated = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def calculate_seller_score(self):
        """Calcule le score vendeur basé sur les transactions"""
        if self.seller_total_transactions == 0:
            return 0.00
        
        # Score basé sur les transactions réussies vs échouées/frauduleuses
        penalty_transactions = self.seller_failed_transactions + (self.seller_fraudulent_transactions * 2)
        score = ((self.seller_successful_transactions - penalty_transactions) / self.seller_total_transactions) * 100
        return max(0.00, min(100.00, score))  # Score entre 0 et 100
    
    def calculate_buyer_score(self):
        """Calcule le score acheteur basé sur les transactions"""
        if self.buyer_total_transactions == 0:
            return 0.00
        
        # Score basé sur les transactions réussies vs litiges abusifs
        penalty_transactions = self.buyer_failed_transactions + self.buyer_disputed_transactions
        score = ((self.buyer_successful_transactions - penalty_transactions) / self.buyer_total_transactions) * 100
        return max(0.00, min(100.00, score))  # Score entre 0 et 100
    
    def get_seller_badge_info(self):
        """Retourne les informations du badge vendeur"""
        badges = {
            'novice': {'name': '🥉 Vendeur Débutant', 'min_score': 0, 'color': '#CD7F32'},
            'confirmed': {'name': '🥈 Vendeur Confirmé', 'min_score': 70, 'color': '#C0C0C0'},
            'expert': {'name': '🥇 Vendeur Expert', 'min_score': 85, 'color': '#FFD700'},
            'master': {'name': '💎 Maître Vendeur', 'min_score': 95, 'color': '#6C5CE7'},
        }
        return badges.get(self.seller_badge, badges['novice'])
    
    def get_buyer_badge_info(self):
        """Retourne les informations du badge acheteur"""
        badges = {
            'novice': {'name': '🛒 Acheteur Novice', 'min_score': 0, 'color': '#95A5A6'},
            'reliable': {'name': '🎯 Acheteur Fiable', 'min_score': 70, 'color': '#3498DB'},
            'premium': {'name': '⭐ Acheteur Premium', 'min_score': 85, 'color': '#F39C12'},
            'vip': {'name': '👑 Acheteur VIP', 'min_score': 95, 'color': '#9B59B6'},
        }
        return badges.get(self.buyer_badge, badges['novice'])
    
    def update_seller_badge(self):
        """Met à jour le badge vendeur basé sur le score"""
        score = self.seller_score
        if score >= 95:
            self.seller_badge = 'master'
        elif score >= 85:
            self.seller_badge = 'expert'
        elif score >= 70:
            self.seller_badge = 'confirmed'
        else:
            self.seller_badge = 'novice'
    
    def update_buyer_badge(self):
        """Met à jour le badge acheteur basé sur le score"""
        score = self.buyer_score
        if score >= 95:
            self.buyer_badge = 'vip'
        elif score >= 85:
            self.buyer_badge = 'premium'
        elif score >= 70:
            self.buyer_badge = 'reliable'
        else:
            self.buyer_badge = 'novice'
    
    def update_reputation(self):
        """Met à jour tous les scores et badges"""
        self.seller_score = self.calculate_seller_score()
        self.buyer_score = self.calculate_buyer_score()
        self.update_seller_badge()
        self.update_buyer_badge()
        self.save()
    
    def __str__(self):
        return f"{self.user.username} - Vendeur: {self.seller_score}% - Acheteur: {self.buyer_score}%"
