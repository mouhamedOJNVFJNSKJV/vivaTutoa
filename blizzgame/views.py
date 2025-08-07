from django.shortcuts import render, get_object_or_404
from django.contrib.auth.models import User, auth
from django.contrib import messages
from django.shortcuts import redirect
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, HttpResponseForbidden
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt
from django.db.models import Q
import os
import json
from django.conf import settings
from .models import Profile, Post, PostImage, PostVideo, Transaction, Chat, Message, Notification, CinetPayTransaction, EscrowTransaction, PayoutRequest, SellerPaymentInfo
import requests
import uuid
from decimal import Decimal


@login_required(login_url='signin')
def index(request):
	user_object = User.objects.get(username=request.user.username)#to get the object of the current logged in user
	user_profile = Profile.objects.get(user=user_object)#use that object to get the profile
	
	# Ne montrer que les posts qui ne sont pas encore vendus
	posts = Post.objects.filter(is_sold=False)
	
	# Filtres
	game_filter = request.GET.get('game')
	price_min = request.GET.get('price_min')
	price_max = request.GET.get('price_max')
	coins_filter = request.GET.get('coins')
	level_filter = request.GET.get('level')
	date_filter = request.GET.get('date')
	sort_by = request.GET.get('sort', 'created_at')
	
	# Appliquer les filtres
	if game_filter and game_filter != 'all':
		posts = posts.filter(game_type=game_filter)
	
	if price_min:
		try:
			posts = posts.filter(price__gte=float(price_min))
		except ValueError:
			pass
	
	if price_max:
		try:
			posts = posts.filter(price__lte=float(price_max))
		except ValueError:
			pass
	
	if coins_filter:
		posts = posts.filter(coins__icontains=coins_filter)
	
	if level_filter:
		posts = posts.filter(level__icontains=level_filter)
	
	if date_filter:
		from datetime import datetime, timedelta
		if date_filter == 'today':
			posts = posts.filter(created_at__date=timezone.now().date())
		elif date_filter == 'week':
			posts = posts.filter(created_at__gte=timezone.now() - timedelta(days=7))
		elif date_filter == 'month':
			posts = posts.filter(created_at__gte=timezone.now() - timedelta(days=30))
	
	# Tri
	if sort_by == 'price_asc':
		posts = posts.order_by('price')
	elif sort_by == 'price_desc':
		posts = posts.order_by('-price')
	elif sort_by == 'created_at':
		posts = posts.order_by('-created_at')
	elif sort_by == 'title':
		posts = posts.order_by('title')
	else:
		posts = posts.order_by('-created_at')
	
	# Vérifier si l'utilisateur a configuré ses informations de paiement
	payment_info_configured = False
	try:
		payment_info = SellerPaymentInfo.objects.get(user=request.user)
		payment_info_configured = payment_info.is_verified
	except SellerPaymentInfo.DoesNotExist:
		pass
	
	# Récupérer les choix de jeux pour le filtre
	game_choices = Post.GAME_CHOICES
	
	# Ajouter les informations de réputation pour chaque post
	from .reputation_utils import get_user_reputation_summary
	posts_with_reputation = []
	for post in posts:
		reputation_summary = get_user_reputation_summary(post.author)
		post.seller_badge = reputation_summary['seller']['badge']
		post.seller_score = reputation_summary['seller']['score']
		posts_with_reputation.append(post)
	
	context = {
		'user_profile': user_profile, 
		'posts': posts_with_reputation,
		'payment_info_configured': payment_info_configured,
		'game_choices': game_choices,
		'current_filters': {
			'game': game_filter,
			'price_min': price_min,
			'price_max': price_max,
			'coins': coins_filter,
			'level': level_filter,
			'date': date_filter,
			'sort': sort_by
		}
	}
	
	return render(request, 'index.html', context)


def signup(request):
	if request.method == "POST":
		username = request.POST['username']
		email = request.POST['email']
		password = request.POST['password']
		password2 = request.POST['password2']
				
		if password == password2 :
			if User.objects.filter(email=email).exists():
				messages.info(request, 'Email Taken')
				return redirect('signup')
			elif User.objects.filter(username=username).exists():
				messages.info(request, 'Username Taken')
				return redirect('signup') 
			else:
				user = User.objects.create_user(username=username, email=email, password=password)
				#User is from our models.py file and gets our user model
				user.save()
				#log user in and redirect to settings page while signing in
				user_login = auth.authenticate(username=username , password=password)
				auth.login(request, user_login)
				#create a profile object for the new user
				user_model = User.objects.get(username=username)
				new_profile = Profile.objects.create(user=user_model, id_user=user_model.id)
				# Above, we have given to the new profile its own model and id
				new_profile.save() 
				return redirect('settings')
		else:
			messages.info(request, ' Les mots de passe ne correspondent pas ')
			return redirect('signup')
	else:
		return render(request, 'signup.html')


def signin(request):
	if request.method == "POST":
		username = request.POST['username'].lower()  # Convert username to lowercase
		password = request.POST['password']
				
		user = auth.authenticate(username=username, password=password)
		if user is not None: #if it's present in our data base
			auth.login(request, user)
			return redirect('/')
		else:
			messages.info(request, 'Les identifiants sont invalides')
			return redirect('signin')
	else:
		return render(request, 'signin.html')
	
@login_required(login_url='signin')
def logout(request):
	auth.logout(request)
	return redirect ('signin')

@login_required(login_url='signin')
def user_settings(request):
	user_profile = Profile.objects.get(user=request.user)
	
	if request.method == 'POST':
		try:
			# Gestion de l'image de profil
			if 'profileimg' in request.FILES:
				# Si une ancienne image existe et n'est pas l'image par défaut, la supprimer
				if user_profile.profileimg and 'default_profile.png' not in user_profile.profileimg.name:
					if os.path.isfile(user_profile.profileimg.path):
						os.remove(user_profile.profileimg.path)
				user_profile.profileimg = request.FILES['profileimg']
			
			# Gestion de la bannière
			if 'banner' in request.FILES:
				# Si une ancienne bannière existe et n'est pas l'image par défaut, la supprimer
				if user_profile.banner and 'default_banner.png' not in user_profile.banner.name:
					if os.path.isfile(user_profile.banner.path):
						os.remove(user_profile.banner.path)
				user_profile.banner = request.FILES['banner']
			
			# Mise à jour des autres champs
			user_profile.bio = request.POST.get('bio', user_profile.bio)
			user_profile.location = request.POST.get('location', user_profile.location)
			
			# Sauvegarde des modifications
			user_profile.save()
			
			messages.success(request, 'Profil mis à jour avec succès!')
			return redirect('settings')
			
		except Exception as e:
			messages.error(request, f'Une erreur est survenue: {str(e)}')
			return redirect('settings')
	
	return render(request, 'settings.html', {'user_profile': user_profile})


def transaction_rules(request):
    """Page des règles de transaction"""
    return render(request, 'transaction_rules.html')

def loading_page(request):
    """Page de chargement"""
    loading_message = request.GET.get('message', 'Chargement en cours...')
    redirect_url = request.GET.get('redirect', '/')
    
    context = {
        'loading_message': loading_message,
        'redirect_url': redirect_url
    }
    return render(request, 'loading.html', context)

@login_required
def create_post(request):
    # Vérifier si l'utilisateur a configuré ses informations de paiement
    try:
        payment_info = SellerPaymentInfo.objects.get(user=request.user)
        if not payment_info.is_verified:
            messages.warning(request, "Vous devez configurer vos informations de paiement avant de pouvoir vendre. Veuillez d'abord configurer vos informations de paiement.")
            return redirect('seller_payment_setup')
    except SellerPaymentInfo.DoesNotExist:
        messages.warning(request, "Vous devez configurer vos informations de paiement avant de pouvoir vendre. Veuillez d'abord configurer vos informations de paiement.")
        return redirect('seller_payment_setup')
    
    if request.method == 'POST':
        # Récupération des données du formulaire
        title = request.POST.get('title')
        game = request.POST.get('game')
        custom_game_name = request.POST.get('custom_game_name')
        coins = request.POST.get('coins')
        level = request.POST.get('level')
        price = request.POST.get('price')
        currency = request.POST.get('currency', 'EUR')
        caption = request.POST.get('caption')
        
        # Validation des données
        if not title or not game or not price or not caption or not coins or not level:
            messages.error(request, "Tous les champs obligatoires doivent être remplis.")
            return render(request, 'create.html')
        
        # Validation spécifique pour les jeux personnalisés
        if game == 'other' and not custom_game_name:
            messages.error(request, "Veuillez spécifier le nom du jeu personnalisé.")
            return render(request, 'create.html')
        
        try:
            price = float(price)
            if price <= 0:
                raise ValueError("Le prix doit être positif")
        except ValueError:
            messages.error(request, "Le prix doit être un nombre positif valide.")
            return render(request, 'create.html')
        
        # Vérification des fichiers
        banner = request.FILES.get('banner')
        images = request.FILES.getlist('images[]')
        
        if not banner:
            messages.error(request, "Une bannière est requise pour créer une annonce.")
            return render(request, 'create.html')
        
        if not images:
            messages.error(request, "Au moins une image supplémentaire est requise.")
            return render(request, 'create.html')
        
        # Création du post
        post = Post.objects.create(
            title=title,
            price=price,
            caption=caption,
            banner=banner,  # Sauvegarder la bannière
            game_type=game,
            custom_game_name=custom_game_name if game == 'other' else None,
            coins=coins,
            level=level,
            author=request.user,
            user=request.user.username
        )

        # Gestion de la vidéo
        video = request.FILES.get('video')
        if video:
            PostVideo.objects.create(
                post=post,
                video=video
            )

        # Gestion des images supplémentaires
        for i, image in enumerate(images[:5]):  # Limiter à 5 images
            if image:
                PostImage.objects.create(
                    post=post,
                    image=image,
                    order=i
                )

        messages.success(request, f"Annonce '{title}' créée avec succès !")
        return redirect('product_detail', post_id=post.id)

    return render(request, 'create.html') 

def product_detail(request, post_id):
    post = get_object_or_404(Post, id=post_id)
    images = PostImage.objects.filter(post=post)
    video = PostVideo.objects.filter(post=post).first()
    
    # Vérifier si le post est déjà vendu
    if post.is_sold:
        messages.info(request, "Ce compte a déjà été vendu.")
    
    # Ajouter les informations de réputation du vendeur
    from .reputation_utils import get_user_reputation_summary
    reputation_summary = get_user_reputation_summary(post.author)
    
    # Ajouter le badge vendeur au post pour l'affichage
    seller_badge = reputation_summary['seller']['badge']
    seller_score = reputation_summary['seller']['score']
    
    return render(request, 'product_detail.html', {
        'post': post,
        'images': images,
        'video': video,
        'is_sold': post.is_sold,
        'seller_badge': seller_badge,
        'seller_score': seller_score,
        'reputation_summary': reputation_summary
    })

@login_required(login_url='signin')
def profile(request, username):
    user_object = get_object_or_404(User, username=username)
    user_profile = Profile.objects.get(user=user_object)
    posts = Post.objects.filter(author=user_object).order_by('-created_at')
    
    # Vous pouvez ajouter ces statistiques si vous les implémentez plus tard
    total_sales = 0  # À implémenter selon votre logique de vente
    rating = None    # À implémenter selon votre système de notation
    
    context = {
        'user_profile': user_profile,
        'posts': posts,
        'total_sales': total_sales,
        'rating': rating
    }
    
    return render(request, 'profile.html', context) 

# Transaction views
@login_required(login_url='signin')
def initiate_transaction(request, post_id):
    # Vérifier que la requête est de type POST
    if request.method != 'POST':
        messages.error(request, "La méthode de requête doit être POST.")
        return redirect('product_detail', post_id=post_id)
        
    post = get_object_or_404(Post, id=post_id)
    messages.success(request, "Traitement de l'achat en cours...")
    
    # Vérifier que l'utilisateur n'achète pas son propre compte
    if post.author == request.user:
        messages.error(request, "Vous ne pouvez pas acheter votre propre compte.")
        return redirect('product_detail', post_id=post_id)
    
    # Vérifier que le compte n'est pas déjà vendu
    if post.is_sold:
        messages.error(request, "Ce compte a déjà été vendu.")
        return redirect('index')
    
    # Créer une nouvelle transaction
    transaction = Transaction.objects.create(
        post=post,
        buyer=request.user,
        seller=post.author,
        amount=post.price,
        status='pending',
        security_period_end=timezone.now() + timezone.timedelta(hours=24)
    )
    
    # Créer un chat pour cette transaction
    chat = Chat.objects.create(transaction=transaction)
    
    # Marquer le compte comme vendu
    post.is_sold = True
    post.save()
    
    # Créer une notification pour le vendeur
    Notification.objects.create(
        user=post.author,
        transaction=transaction,
        type='purchase_intent',
        title='Nouvelle intention d\'achat',
        content=f"{request.user.username} souhaite acheter votre compte {post.title} pour {post.price} €."
    )
    
    # Rediriger vers la page de détail de la transaction
    return redirect('transaction_detail', transaction_id=transaction.id)

@login_required(login_url='signin')
def transaction_list(request):
    # Récupérer toutes les transactions de l'utilisateur (achats et ventes)
    purchases = Transaction.objects.filter(buyer=request.user).order_by('-created_at')
    sales = Transaction.objects.filter(seller=request.user).order_by('-created_at')
    
    context = {
        'purchases': purchases,
        'sales': sales
    }
    
    return render(request, 'transactions.html', context)

@login_required(login_url='signin')
def transaction_detail(request, transaction_id):
    transaction = get_object_or_404(Transaction, id=transaction_id)
    
    # Vérifier que l'utilisateur est bien le vendeur ou l'acheteur
    if request.user != transaction.buyer and request.user != transaction.seller:
        return HttpResponseForbidden("Vous n'êtes pas autorisé à voir cette transaction.")
    
    # Récupérer le chat associé à cette transaction
    chat = get_object_or_404(Chat, transaction=transaction)
    
    # Récupérer les messages du chat
    messages_list = Message.objects.filter(chat=chat).order_by('created_at')
    
    # Vérifier si le paiement CinetPay est validé
    cinetpay_payment_validated = False
    if hasattr(transaction, 'cinetpay_transaction'):
        cinetpay_payment_validated = transaction.cinetpay_transaction.status in ['payment_received', 'in_escrow', 'escrow_released', 'completed']
    
    context = {
        'transaction': transaction,
        'chat': chat,
        'messages': messages_list,
        'is_buyer': request.user == transaction.buyer,
        'is_seller': request.user == transaction.seller,
        'in_security_period': transaction.is_in_security_period(),
        'security_period_end': transaction.security_period_end,
        'cinetpay_payment_validated': cinetpay_payment_validated
    }
    
    return render(request, 'transaction_detail.html', context)

@login_required(login_url='signin')
def complete_transaction(request, transaction_id):
    transaction = get_object_or_404(Transaction, id=transaction_id)
    
    # Vérifier que l'utilisateur est bien l'acheteur
    if request.user != transaction.buyer:
        return HttpResponseForbidden("Seul l'acheteur peut confirmer la transaction.")
    
    # Mettre à jour le statut de la transaction
    transaction.status = 'completed'
    transaction.completed_at = timezone.now()
    transaction.save()
    
    messages.success(request, "Transaction complétée avec succès. Le vendeur recevra son paiement.")
    return redirect('transaction_detail', transaction_id=transaction.id)

@login_required(login_url='signin')
def dispute_transaction(request, transaction_id):
    transaction = get_object_or_404(Transaction, id=transaction_id)
    
    # Vérifier que l'utilisateur est bien l'acheteur
    if request.user != transaction.buyer:
        return HttpResponseForbidden("Seul l'acheteur peut signaler un problème.")
    
    # Vérifier que la transaction est toujours dans la période de sécurité
    if not transaction.is_in_security_period():
        messages.error(request, "La période de sécurité est terminée. Vous ne pouvez plus signaler de problème.")
        return redirect('transaction_detail', transaction_id=transaction.id)
    
    # Mettre à jour le statut de la transaction
    transaction.status = 'disputed'
    transaction.save()
    
    # Ici, on pourrait ajouter la logique pour vérifier le compte
    # et déterminer si c'est un fake_seller ou un fake_buyer
    
    messages.info(request, "Votre signalement a été pris en compte. Notre équipe va examiner votre cas.")
    return redirect('transaction_detail', transaction_id=transaction.id)

# Chat views
@login_required(login_url='signin')
def chat_list(request):
    # Récupérer tous les chats de l'utilisateur
    buyer_transactions = Transaction.objects.filter(buyer=request.user)
    seller_transactions = Transaction.objects.filter(seller=request.user)
    
    buyer_chats = Chat.objects.filter(transaction__in=buyer_transactions).order_by('-created_at')
    seller_chats = Chat.objects.filter(transaction__in=seller_transactions).order_by('-created_at')
    
    context = {
        'buyer_chats': buyer_chats,
        'seller_chats': seller_chats
    }
    
    return render(request, 'chat_list.html', context)

@login_required(login_url='signin')
def chat_detail(request, chat_id):
    chat = get_object_or_404(Chat, id=chat_id)
    
    # Vérifier que l'utilisateur est bien le vendeur ou l'acheteur
    if request.user != chat.transaction.buyer and request.user != chat.transaction.seller:
        return HttpResponseForbidden("Vous n'êtes pas autorisé à voir ce chat.")
    
    # Récupérer les messages du chat
    messages_list = Message.objects.filter(chat=chat).order_by('created_at')
    
    # Marquer les messages non lus comme lus
    unread_messages = messages_list.filter(is_read=False).exclude(sender=request.user)
    for msg in unread_messages:
        msg.is_read = True
        msg.save()
    
    context = {
        'chat': chat,
        'messages': messages_list,
        'transaction': chat.transaction
    }
    
    return render(request, 'chat_detail.html', context)

@login_required(login_url='signin')
@require_POST
def send_message(request, chat_id):
    chat = get_object_or_404(Chat, id=chat_id)
    
    # Vérifier que l'utilisateur est bien le vendeur ou l'acheteur
    if request.user != chat.transaction.buyer and request.user != chat.transaction.seller:
        return HttpResponseForbidden("Vous n'êtes pas autorisé à envoyer des messages dans ce chat.")
    
    content = request.POST.get('content', '').strip()
    if content:
        # Créer un nouveau message
        message = Message.objects.create(
            chat=chat,
            sender=request.user,
            content=content
        )
        
        # Déterminer le destinataire de la notification
        recipient = chat.transaction.seller if request.user == chat.transaction.buyer else chat.transaction.buyer
        
        # Créer une notification pour le destinataire
        Notification.objects.create(
            user=recipient,
            transaction=chat.transaction,
            message=message,
            type='new_message',
            title='Nouveau message',
            content=f"{request.user.username} vous a envoyé un message concernant {chat.transaction.post.title}."
        )
        
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({
                'status': 'success',
                'message': {
                    'id': str(message.id),
                    'content': message.content,
                    'sender': message.sender.username,
                    'created_at': message.created_at.strftime('%H:%M:%S'),
                    'is_mine': True
                }
            })
        
        return redirect('chat_detail', chat_id=chat_id)
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'status': 'error', 'message': 'Le message ne peut pas être vide.'})
    
    messages.error(request, "Le message ne peut pas être vide.")
    return redirect('chat_detail', chat_id=chat_id)

@login_required(login_url='signin')
def get_messages(request, chat_id):
    chat = get_object_or_404(Chat, id=chat_id)
    
    # Vérifier que l'utilisateur est bien le vendeur ou l'acheteur
    if request.user != chat.transaction.buyer and request.user != chat.transaction.seller:
        return HttpResponseForbidden("Vous n'êtes pas autorisé à voir ce chat.")
    
    # Récupérer les messages du chat
    messages_list = Message.objects.filter(chat=chat).order_by('created_at')
    
    # Marquer les messages non lus comme lus
    unread_messages = messages_list.filter(is_read=False).exclude(sender=request.user)
    for msg in unread_messages:
        msg.is_read = True
        msg.save()
    
    # Formater les messages pour la réponse JSON
    messages_data = [{
        'id': str(msg.id),
        'content': msg.content,
        'sender': msg.sender.username,
        'created_at': msg.created_at.strftime('%H:%M:%S'),
        'is_mine': msg.sender == request.user
    } for msg in messages_list]
    
    return JsonResponse({'messages': messages_data})

@login_required(login_url='signin')
def active_chats(request):
    # Récupérer les transactions où l'utilisateur est acheteur ou vendeur
    buyer_transactions = Transaction.objects.filter(buyer=request.user, status__in=['pending', 'processing'])
    seller_transactions = Transaction.objects.filter(seller=request.user, status__in=['pending', 'processing'])
    
    # Récupérer les chats associés à ces transactions
    chats = Chat.objects.filter(
        Q(transaction__in=buyer_transactions) | 
        Q(transaction__in=seller_transactions)
    )
    
    # Formater les données des chats pour la réponse JSON
    chats_data = []
    for chat in chats:
        transaction = chat.transaction
        is_buyer = transaction.buyer == request.user
        other_user = transaction.seller if is_buyer else transaction.buyer
        
        # Compter les messages non lus
        unread_count = Message.objects.filter(
            chat=chat, 
            is_read=False, 
            sender=other_user
        ).count()
        
        # Récupérer l'image de profil de l'autre utilisateur
        try:
            profile = Profile.objects.get(user=other_user)
            profile_img = profile.profileimg.url if profile.profileimg else '/media/default_profile.png'
        except Profile.DoesNotExist:
            profile_img = '/media/default_profile.png'
        
        chats_data.append({
            'id': str(chat.id),
            'post_title': transaction.post.title,
            'is_buyer': is_buyer,
            'buyer_username': transaction.buyer.username,
            'seller_username': transaction.seller.username,
            'other_user_profile_img': profile_img,
            'unread_count': unread_count,
            'created_at': chat.created_at.strftime('%Y-%m-%d %H:%M:%S')
        })
    
    # Trier les chats par date de création (plus récent en premier)
    chats_data.sort(key=lambda x: x['created_at'], reverse=True)
    
    return JsonResponse({'chats': chats_data})


# Vues pour les notifications
@login_required(login_url='signin')
def notifications_list(request):
    user_object = User.objects.get(username=request.user.username)
    user_profile = Profile.objects.get(user=user_object)
    
    # Récupérer les notifications de l'utilisateur
    notifications = Notification.objects.filter(user=request.user).order_by('-created_at')
    
    context = {
        'user_profile': user_profile,
        'notifications': notifications
    }
    
    return render(request, 'notifications.html', context)

@login_required(login_url='signin')
@require_POST
def mark_notification_read(request, notification_id):
    notification = get_object_or_404(Notification, id=notification_id, user=request.user)
    notification.is_read = True
    notification.save()
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'status': 'success'})
    
    # Rediriger en fonction du type de notification
    if notification.transaction:
        if notification.message:
            return redirect('chat_detail', chat_id=notification.message.chat.id)
        else:
            return redirect('transaction_detail', transaction_id=notification.transaction.id)
    
    return redirect('notifications_list')

@login_required(login_url='signin')
def get_unread_notifications_count(request):
    count = Notification.objects.filter(user=request.user, is_read=False).count()
    return JsonResponse({'count': count})


# Vues CinetPay
@login_required(login_url='signin')
def initiate_cinetpay_payment(request, transaction_id):
    """
    Initialise un paiement CinetPay pour une transaction
    """
    transaction = get_object_or_404(Transaction, id=transaction_id)
    
    # Vérifier que l'utilisateur est bien l'acheteur
    if request.user != transaction.buyer:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({
                'success': False,
                'error': 'Seul l\'acheteur peut initier le paiement.'
            })
        return HttpResponseForbidden("Seul l'acheteur peut initier le paiement.")
    
    # Vérifier que le paiement n'a pas déjà été initié
    if hasattr(transaction, 'cinetpay_transaction'):
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({
                'success': False,
                'error': 'Le paiement a déjà été initié pour cette transaction.'
            })
        messages.info(request, "Le paiement a déjà été initié pour cette transaction.")
        return redirect('transaction_detail', transaction_id=transaction.id)
    
    if request.method == 'POST':
        try:
            print("=== DÉBUT TRAITEMENT CINETPAY ===")
            
            # Récupérer les données du formulaire
            customer_name = request.POST.get('customer_name')
            customer_surname = request.POST.get('customer_surname')
            customer_phone_number = request.POST.get('customer_phone_number')
            customer_email = request.POST.get('customer_email')
            customer_address = request.POST.get('customer_address')
            customer_city = request.POST.get('customer_city')
            customer_country = request.POST.get('customer_country')
            customer_state = request.POST.get('customer_state')
            customer_zip_code = request.POST.get('customer_zip_code')
            
            print(f"Données reçues: {customer_name}, {customer_surname}, {customer_phone_number}")
            
            # Validation des données
            if not all([customer_name, customer_surname, customer_phone_number, customer_email, 
                       customer_address, customer_city, customer_country, customer_state, customer_zip_code]):
                error_msg = "Tous les champs sont obligatoires."
                print("Erreur: Champs manquants")
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse({
                        'success': False,
                        'error': error_msg
                    })
                messages.error(request, error_msg)
                return render(request, 'cinetpay_payment_form.html', {
                    'transaction': transaction,
                    'user_profile': Profile.objects.get(user=request.user)
                })
            
            # Générer un ID de transaction unique
            cinetpay_transaction_id = f"BLIZZ_{uuid.uuid4().hex[:16].upper()}"
            print(f"Transaction ID généré: {cinetpay_transaction_id}")
            
            # Préparer les données pour l'API CinetPay
            payment_data = {
                "apikey": settings.CINETPAY_API_KEY,
                "site_id": settings.CINETPAY_SITE_ID,
                "transaction_id": cinetpay_transaction_id,
                "amount": int(float(transaction.amount) * 100),  # Montant en centimes
                "currency": "XOF",
                "description": f"Paiement pour {transaction.post.title}",
                "notify_url": f"{settings.BASE_URL}/cinetpay/notify/",
                "return_url": f"{settings.BASE_URL}/transaction/{transaction.id}/",
                "channels": "ALL",
                "lang": "FR",
                "metadata": f"transaction_{transaction.id}",
                "customer_id": str(request.user.id),
                "customer_name": customer_name,
                "customer_surname": customer_surname,
                "customer_phone_number": customer_phone_number,
                "customer_email": customer_email,
                "customer_address": customer_address,
                "customer_city": customer_city,
                "customer_country": customer_country,
                "customer_state": customer_state,
                "customer_zip_code": customer_zip_code,
            }
            
            print(f"Données envoyées à CinetPay: {payment_data}")
            print(f"API Key: {settings.CINETPAY_API_KEY}")
            print(f"Site ID: {settings.CINETPAY_SITE_ID}")
            
            # Appel à l'API CinetPay
            response = requests.post(
                'https://api-checkout.cinetpay.com/v2/payment',
                json=payment_data,
                headers={'Content-Type': 'application/json'}
            )
            
            print(f"Réponse CinetPay - Status: {response.status_code}")
            print(f"Réponse CinetPay - Contenu: {response.text}")
            
            if response.status_code == 200:
                response_data = response.json()
                
                if response_data.get('code') == '201':
                    # Créer l'enregistrement CinetPayTransaction
                    cinetpay_transaction = CinetPayTransaction.objects.create(
                        transaction=transaction,
                        customer_id=str(request.user.id),
                        customer_name=customer_name,
                        customer_surname=customer_surname,
                        customer_phone_number=customer_phone_number,
                        customer_email=customer_email,
                        customer_address=customer_address,
                        customer_city=customer_city,
                        customer_country=customer_country,
                        customer_state=customer_state,
                        customer_zip_code=customer_zip_code,
                        seller_phone_number="",
                        seller_country="",
                        seller_operator="",
                        amount=transaction.amount,
                        currency="XOF",
                        cinetpay_transaction_id=cinetpay_transaction_id,
                        payment_url=response_data['data']['payment_url'],
                        payment_token=response_data['data'].get('token', ''),
                        status='pending_payment'
                    )
                    
                    # Créer l'escrow
                    EscrowTransaction.objects.create(
                        cinetpay_transaction=cinetpay_transaction,
                        amount=transaction.amount,
                        currency="XOF"
                    )
                    
                    payment_url = response_data['data']['payment_url']
                    print(f"Redirection vers: {payment_url}")
                    
                    # Retourner une réponse JSON pour la redirection côté client
                    return JsonResponse({
                        'success': True,
                        'redirect_url': payment_url,
                        'message': 'Paiement initié avec succès. Redirection vers CinetPay...'
                    })
                else:
                    error_msg = f"Erreur CinetPay: {response_data.get('message', 'Erreur inconnue')}"
                    print(f"Erreur CinetPay: {error_msg}")
                    return JsonResponse({
                        'success': False,
                        'error': error_msg
                    })
            else:
                error_msg = f"Erreur HTTP {response.status_code} lors de la communication avec CinetPay"
                print(error_msg)
                return JsonResponse({
                    'success': False,
                    'error': error_msg
                })
                
        except Exception as e:
            error_msg = f"Erreur lors de l'initialisation du paiement: {str(e)}"
            print(f"Exception: {error_msg}")
            return JsonResponse({
                'success': False,
                'error': error_msg
            })
    
    # Afficher le formulaire de paiement
    return render(request, 'cinetpay_payment_form.html', {
        'transaction': transaction,
        'user_profile': Profile.objects.get(user=request.user)
    })


@csrf_exempt
def cinetpay_notification(request):
    """
    Endpoint de notification CinetPay
    """
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            
            # Validation de la signature CinetPay (optionnel mais recommandé)
            # Vous pouvez implémenter la validation HMAC ici si nécessaire
            
            # Récupérer la transaction CinetPay
            cinetpay_transaction = get_object_or_404(
                CinetPayTransaction, 
                cinetpay_transaction_id=data.get('transaction_id')
            )
            
            # Vérifier le statut du paiement
            payment_status = data.get('status')
            
            if payment_status == 'ACCEPTED':
                # Paiement accepté
                cinetpay_transaction.status = 'payment_received'
                cinetpay_transaction.payment_received_at = timezone.now()
                cinetpay_transaction.save()
                
                # Mettre à jour le statut de la transaction
                transaction = cinetpay_transaction.transaction
                transaction.status = 'processing'
                transaction.save()
                
                # Créer une notification pour le vendeur
                Notification.objects.create(
                    user=transaction.seller,
                    transaction=transaction,
                    type='transaction_update',
                    title='Paiement reçu',
                    content=f"Le paiement pour {transaction.post.title} a été reçu. Vous pouvez maintenant échanger avec l'acheteur."
                )
                
                # Log pour debugging
                print(f"Paiement accepté pour la transaction {cinetpay_transaction.cinetpay_transaction_id}")
                
            elif payment_status == 'REFUSED':
                # Paiement refusé
                cinetpay_transaction.status = 'failed'
                cinetpay_transaction.save()
                
                # Mettre à jour le statut de la transaction
                transaction = cinetpay_transaction.transaction
                transaction.status = 'cancelled'
                transaction.save()
                
                # Remettre le post en vente
                post = transaction.post
                post.is_sold = False
                post.save()
                
                # Log pour debugging
                print(f"Paiement refusé pour la transaction {cinetpay_transaction.cinetpay_transaction_id}")
            
            # Toujours retourner un succès pour éviter les retry de CinetPay
            return JsonResponse({'status': 'success'})
            
        except Exception as e:
            print(f"Erreur dans la notification CinetPay: {str(e)}")
            return JsonResponse({'status': 'error', 'message': str(e)})
    
    return JsonResponse({'status': 'error', 'message': 'Method not allowed'})


@login_required(login_url='signin')
def cinetpay_payment_success(request, transaction_id):
    """
    Page de succès après paiement CinetPay
    """
    transaction = get_object_or_404(Transaction, id=transaction_id)
    
    # Vérifier que l'utilisateur est bien l'acheteur
    if request.user != transaction.buyer:
        return HttpResponseForbidden("Accès non autorisé.")
    
    return render(request, 'cinetpay_success.html', {
        'transaction': transaction
    })


@login_required(login_url='signin')
def cinetpay_payment_failed(request, transaction_id):
    """
    Page d'échec après paiement CinetPay
    """
    transaction = get_object_or_404(Transaction, id=transaction_id)
    
    # Vérifier que l'utilisateur est bien l'acheteur
    if request.user != transaction.buyer:
        return HttpResponseForbidden("Accès non autorisé.")
    
    return render(request, 'cinetpay_failed.html', {
        'transaction': transaction
    })


@login_required(login_url='signin')
def seller_payment_setup(request):
    """
    Configuration des informations de paiement du vendeur
    """
    # Récupérer ou créer les informations de paiement
    payment_info, created = SellerPaymentInfo.objects.get_or_create(user=request.user)
    
    if request.method == 'POST':
        try:
            # Récupérer les données du formulaire
            payment_info.preferred_payment_method = request.POST.get('preferred_payment_method', 'mobile_money')
            payment_info.country = request.POST.get('country', 'SN')
            
            # Informations Mobile Money
            if payment_info.preferred_payment_method == 'mobile_money':
                payment_info.phone_number = request.POST.get('phone_number', '').strip()
                payment_info.operator = request.POST.get('operator', '').strip()
                
                # Validation
                if not payment_info.phone_number:
                    messages.error(request, 'Le numéro de téléphone est requis pour Mobile Money.')
                    return render(request, 'seller_payment_setup.html', {'payment_info': payment_info})
                
                if not payment_info.operator:
                    messages.error(request, 'L\'opérateur Mobile Money est requis.')
                    return render(request, 'seller_payment_setup.html', {'payment_info': payment_info})
                
                # Vérification automatique pour Mobile Money
                payment_info.is_verified = True
                payment_info.verified_at = timezone.now()
            
            # Informations Bancaires
            elif payment_info.preferred_payment_method == 'bank_transfer':
                payment_info.bank_name = request.POST.get('bank_name', '').strip()
                payment_info.account_number = request.POST.get('account_number', '').strip()
                payment_info.account_holder_name = request.POST.get('account_holder_name', '').strip()
                payment_info.swift_code = request.POST.get('swift_code', '').strip()
                payment_info.iban = request.POST.get('iban', '').strip()
                
                # Validation
                if not payment_info.bank_name or not payment_info.account_number:
                    messages.error(request, 'Le nom de la banque et le numéro de compte sont requis.')
                    return render(request, 'seller_payment_setup.html', {'payment_info': payment_info})
                
                # Vérification automatique pour les virements bancaires
                payment_info.is_verified = True
                payment_info.verified_at = timezone.now()
            
            # Informations Carte
            elif payment_info.preferred_payment_method == 'card':
                payment_info.card_holder_name = request.POST.get('card_holder_name', '').strip()
                payment_info.card_number = request.POST.get('card_number', '').strip()
                
                # Validation
                if not payment_info.card_holder_name:
                    messages.error(request, 'Le nom du titulaire de la carte est requis.')
                    return render(request, 'seller_payment_setup.html', {'payment_info': payment_info})
                
                # Vérification automatique pour les cartes
                payment_info.is_verified = True
                payment_info.verified_at = timezone.now()
            
            # Sauvegarder les informations
            payment_info.save()
            
            # Rediriger vers la page d'accueil avec un message de succès
            messages.success(request, 'Vos informations de paiement ont été configurées avec succès ! Vous pouvez maintenant créer des produits à vendre.')
            return redirect('index')
            
        except Exception as e:
            messages.error(request, f'Erreur lors de la sauvegarde: {str(e)}')
            return render(request, 'seller_payment_setup.html', {'payment_info': payment_info})
    
    return render(request, 'seller_payment_setup.html', {'payment_info': payment_info})


@login_required(login_url='signin')
def reset_payment_info(request):
    """
    Réinitialiser les informations de paiement en cas d'erreur
    """
    if request.method == 'POST':
        try:
            payment_info = SellerPaymentInfo.objects.get(user=request.user)
            # Réinitialiser les informations
            payment_info.phone_number = ""
            payment_info.operator = ""
            payment_info.bank_name = ""
            payment_info.account_number = ""
            payment_info.account_holder_name = ""
            payment_info.swift_code = ""
            payment_info.iban = ""
            payment_info.card_holder_name = ""
            payment_info.card_number = ""
            payment_info.is_verified = False
            payment_info.verified_at = None
            payment_info.save()
            
            messages.success(request, 'Vos informations de paiement ont été réinitialisées. Vous pouvez les reconfigurer.')
            return redirect('seller_payment_setup')
            
        except SellerPaymentInfo.DoesNotExist:
            messages.error(request, 'Aucune information de paiement trouvée.')
            return redirect('seller_payment_setup')
    
    return redirect('seller_payment_setup')


@login_required(login_url='signin')
def request_payout(request, transaction_id):
    """
    Cette fonction est dépréciée - les paiements sont maintenant automatiques
    quand l'acheteur confirme la réception
    """
    messages.warning(request, "Les paiements sont maintenant automatiques. L'argent sera envoyé automatiquement quand l'acheteur confirme la réception.")
    return redirect('transaction_detail', transaction_id=transaction_id)

@login_required(login_url='signin')
def confirm_reception(request, transaction_id):
    """
    L'acheteur confirme la réception du produit
    Cela déclenche automatiquement le paiement au vendeur
    """
    transaction = get_object_or_404(Transaction, id=transaction_id)
    
    # Vérifier que l'utilisateur est bien l'acheteur
    if request.user != transaction.buyer:
        return HttpResponseForbidden("Seul l'acheteur peut confirmer la réception.")
    
    # Vérifier que la transaction est en cours
    if transaction.status != 'processing':
        messages.error(request, 'La transaction doit être en cours pour confirmer la réception.')
        return redirect('transaction_detail', transaction_id=transaction.id)
    
    # Vérifier qu'il y a une transaction CinetPay
    try:
        cinetpay_transaction = transaction.cinetpay_transaction
        if cinetpay_transaction.status != 'payment_received':
            messages.error(request, 'Le paiement n\'a pas encore été reçu.')
            return redirect('transaction_detail', transaction_id=transaction.id)
    except CinetPayTransaction.DoesNotExist:
        messages.error(request, 'Aucune transaction CinetPay trouvée.')
        return redirect('transaction_detail', transaction_id=transaction.id)
    
    # Vérifier que le vendeur a configuré ses informations de paiement
    try:
        payment_info = transaction.seller.payment_info
        if not payment_info.is_verified:
            messages.error(request, 'Le vendeur n\'a pas encore configuré ses informations de paiement.')
            return redirect('transaction_detail', transaction_id=transaction.id)
    except SellerPaymentInfo.DoesNotExist:
        messages.error(request, 'Le vendeur n\'a pas encore configuré ses informations de paiement.')
        return redirect('transaction_detail', transaction_id=transaction.id)
    
    if request.method == 'POST':
        # Créer ou récupérer l'escrow transaction
        escrow_transaction, created = EscrowTransaction.objects.get_or_create(
            cinetpay_transaction=cinetpay_transaction,
            defaults={
                'amount': cinetpay_transaction.seller_amount,
                'currency': cinetpay_transaction.currency
            }
        )
        
        # Créer la demande de paiement automatique
        payout_request = PayoutRequest.objects.create(
            escrow_transaction=escrow_transaction,
            amount=cinetpay_transaction.seller_amount,
            currency=cinetpay_transaction.currency,
            recipient_phone=payment_info.phone_number or '',
            recipient_country=payment_info.country,
            recipient_operator=payment_info.operator or ''
        )
        
        # Mettre à jour le statut de l'escrow
        escrow_transaction.status = 'released'
        escrow_transaction.released_at = timezone.now()
        escrow_transaction.save()
        
        # Mettre à jour le statut de la transaction CinetPay
        cinetpay_transaction.status = 'escrow_released'
        cinetpay_transaction.escrow_released_at = timezone.now()
        cinetpay_transaction.save()
        
        # Mettre à jour le statut de la transaction principale
        transaction.status = 'completed'
        transaction.completed_at = timezone.now()
        transaction.save()
        
        # Intégrer le système de réputation
        from .reputation_utils import evaluate_transaction_completion
        
        # Évaluer la transaction comme réussie (l'acheteur confirme la réception)
        evaluate_transaction_completion(
            transaction=transaction,
            buyer_confirms=True,
            seller_confirms=True,
            is_fraudulent=False
        )
        
        # Créer des notifications
        Notification.objects.create(
            user=transaction.seller,
            transaction=transaction,
            type='transaction_update',
            title='Paiement envoyé',
            content=f'L\'acheteur a confirmé la réception. Votre paiement de {cinetpay_transaction.seller_amount} {cinetpay_transaction.currency} a été envoyé.'
        )
        
        Notification.objects.create(
            user=transaction.buyer,
            transaction=transaction,
            type='transaction_update',
            title='Réception confirmée',
            content=f'Vous avez confirmé la réception de {transaction.post.title}. Le vendeur a reçu son paiement.'
        )
        
        messages.success(request, 'Réception confirmée ! Le vendeur a reçu son paiement.')
        return redirect('transaction_detail', transaction_id=transaction.id)
    
    return render(request, 'confirm_reception.html', {
        'transaction': transaction,
        'cinetpay_transaction': cinetpay_transaction
    })

@login_required(login_url='signin')
def simulate_cinetpay_payment(request, transaction_id):
    """
    Simulation de paiement CinetPay pour les tests (quand sandbox indisponible)
    """
    transaction = get_object_or_404(Transaction, id=transaction_id)
    
    # Vérifier que l'utilisateur est bien l'acheteur
    if request.user != transaction.buyer:
        return HttpResponseForbidden("Seul l'acheteur peut initier le paiement.")
    
    # Vérifier que la transaction est en attente
    if transaction.status != 'pending':
        messages.error(request, 'La transaction doit être en attente pour initier le paiement.')
        return redirect('transaction_detail', transaction_id=transaction.id)
    
    if request.method == 'POST':
        try:
            # Récupérer les données du formulaire
            customer_name = request.POST.get('customer_name', '').strip()
            customer_surname = request.POST.get('customer_surname', '').strip()
            customer_phone_number = request.POST.get('customer_phone_number', '').strip()
            customer_email = request.POST.get('customer_email', '').strip()
            customer_address = request.POST.get('customer_address', '').strip()
            customer_city = request.POST.get('customer_city', '').strip()
            customer_country = request.POST.get('customer_country', 'SN').strip()
            customer_state = request.POST.get('customer_state', 'DK').strip()
            customer_zip_code = request.POST.get('customer_zip_code', '20000').strip()
            
            # Validation des données
            if not all([customer_name, customer_surname, customer_phone_number, customer_email]):
                messages.error(request, 'Tous les champs obligatoires doivent être remplis.')
                return render(request, 'simulate_payment_form.html', {
                    'transaction': transaction,
                    'user_profile': Profile.objects.get(user=request.user)
                })
            
            # Générer un ID de transaction CinetPay simulé
            cinetpay_transaction_id = f"BLIZZ_SIM_{uuid.uuid4().hex[:16].upper()}"
            
            # Créer l'enregistrement CinetPayTransaction simulé
            cinetpay_transaction = CinetPayTransaction.objects.create(
                transaction=transaction,
                customer_id=str(request.user.id),
                customer_name=customer_name,
                customer_surname=customer_surname,
                customer_phone_number=customer_phone_number,
                customer_email=customer_email,
                customer_address=customer_address,
                customer_city=customer_city,
                customer_country=customer_country,
                customer_state=customer_state,
                customer_zip_code=customer_zip_code,
                seller_phone_number="",
                seller_country="",
                seller_operator="",
                amount=transaction.amount,
                currency="XOF",
                cinetpay_transaction_id=cinetpay_transaction_id,
                payment_url=f"http://localhost:8000/simulate-payment-success/{transaction.id}/",
                payment_token=f"SIM_TOKEN_{uuid.uuid4().hex[:32]}",
                status='payment_received'  # Simuler un paiement reçu immédiatement
            )
            
            # Créer l'escrow simulé
            EscrowTransaction.objects.create(
                cinetpay_transaction=cinetpay_transaction,
                amount=transaction.amount,
                currency="XOF"
            )
            
            # Mettre à jour le statut de la transaction
            transaction.status = 'processing'
            transaction.save()
            
            # Créer une notification
            Notification.objects.create(
                user=transaction.seller,
                transaction=transaction,
                type='transaction_update',
                title='Paiement simulé reçu',
                content=f'Un paiement simulé de {transaction.amount} XOF a été reçu pour {transaction.post.title}.'
            )
            
            messages.success(request, 'Paiement simulé avec succès ! Vous pouvez maintenant confirmer la réception.')
            return redirect('transaction_detail', transaction_id=transaction.id)
            
        except Exception as e:
            error_msg = f"Erreur lors de la simulation du paiement: {str(e)}"
            print(f"Exception: {error_msg}")
            messages.error(request, error_msg)
            return render(request, 'simulate_payment_form.html', {
                'transaction': transaction,
                'user_profile': Profile.objects.get(user=request.user)
            })
    
    # Afficher le formulaire de simulation
    return render(request, 'simulate_payment_form.html', {
        'transaction': transaction,
        'user_profile': Profile.objects.get(user=request.user)
    })

@login_required(login_url='signin')
def delete_post(request, post_id):
    """Permet au vendeur de supprimer son produit et tout ce qui y est lié"""
    try:
        post = Post.objects.get(id=post_id)
        
        # Vérifier que l'utilisateur connecté est bien le vendeur
        if post.author != request.user:
            messages.error(request, "Vous n'êtes pas autorisé à supprimer ce produit.")
            return redirect('index')
        
        # Vérifier s'il y a des transactions en cours
        active_transactions = post.transactions.filter(
            status__in=['pending', 'processing']
        )
        
        if active_transactions.exists():
            messages.error(request, "Impossible de supprimer ce produit car il y a des transactions en cours.")
            return redirect('product_detail', post_id=post_id)
        
        # Supprimer le produit (cela supprimera automatiquement les images, vidéos, etc.)
        post_title = post.title
        post.delete()
        
        messages.success(request, f"Le produit '{post_title}' a été supprimé avec succès.")
        return redirect('index')
        
    except Post.DoesNotExist:
        messages.error(request, "Produit introuvable.")
        return redirect('index')
    except Exception as e:
        messages.error(request, f"Erreur lors de la suppression: {str(e)}")
        return redirect('index')


@login_required(login_url='signin')
def profile(request, username):
    """
    Affiche le profil d'un utilisateur avec ses badges de réputation
    """
    from .reputation_utils import get_user_reputation_summary
    
    try:
        # Récupérer l'utilisateur et son profil
        profile_user = User.objects.get(username=username)
        user_profile = Profile.objects.get(user=profile_user)
        
        # Récupérer les posts de l'utilisateur
        posts = Post.objects.filter(author=profile_user).order_by('-created_at')
        
        # Calculer les statistiques de vente
        total_sales = Transaction.objects.filter(
            seller=profile_user, 
            status='completed'
        ).count()
        
        # Récupérer le résumé de réputation
        reputation_summary = get_user_reputation_summary(profile_user)
        
        # Calculer une note globale (moyenne des scores vendeur et acheteur)
        seller_score = reputation_summary['seller']['score'] if reputation_summary['seller']['total_transactions'] > 0 else 0
        buyer_score = reputation_summary['buyer']['score'] if reputation_summary['buyer']['total_transactions'] > 0 else 0
        
        if reputation_summary['seller']['total_transactions'] > 0 and reputation_summary['buyer']['total_transactions'] > 0:
            overall_rating = (seller_score + buyer_score) / 2
        elif reputation_summary['seller']['total_transactions'] > 0:
            overall_rating = seller_score
        elif reputation_summary['buyer']['total_transactions'] > 0:
            overall_rating = buyer_score
        else:
            overall_rating = None
        
        context = {
            'user_profile': user_profile,
            'posts': posts,
            'total_sales': total_sales,
            'rating': f"{overall_rating:.1f}" if overall_rating else "N/A",
            'reputation_summary': reputation_summary,
        }
        
        return render(request, 'profile.html', context)
        
    except User.DoesNotExist:
        messages.error(request, "Utilisateur introuvable.")
        return redirect('index')
    except Profile.DoesNotExist:
        messages.error(request, "Profil introuvable.")
        return redirect('index')
    except Exception as e:
        messages.error(request, f"Erreur lors du chargement du profil: {str(e)}")
        return redirect('index')