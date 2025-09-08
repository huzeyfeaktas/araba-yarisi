import cv2
import mediapipe as mp
import pygame
import math
import random
import os
import numpy as np
from pygame import gfxdraw

# Pygame başlatma
pygame.init()
WIDTH, HEIGHT = 800, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Yarış")

# Sesler (pygame ile basit ses efekti simülasyonu, dosya olmadan)
pygame.mixer.init()
engine_sound = pygame.mixer.Sound(pygame.mixer.Sound(buffer=b'\x00\x01' * 1000))  # Basit motor sesi simülasyonu
crash_sound = pygame.mixer.Sound(pygame.mixer.Sound(buffer=b'\xFF\x00' * 500))   # Basit çarpışma sesi simülasyonu

# Araba ayarları
car_width, car_height = 60, 120
car_x = WIDTH // 2 - car_width // 2
car_y = HEIGHT - car_height - 20
car_speed = 5
car_angle = 0  # Arabanın dönüş açısı

# Yol ayarları
road_speed = 5
road_y = 0
lane_width = WIDTH // 3
road_marks = []
for i in range(20):  # Yol üzerinde çizgiler oluştur
    y = i * 40 - 40
    road_marks.append(y)

# Engel (düşman arabalar) ayarları
enemy_width, enemy_height = 60, 120
enemies = []
enemy_speed = 5
base_enemy_speed = 5  # Başlangıç hızı
spawn_timer = 0
enemy_colors = [(255, 0, 0), (0, 0, 255), (255, 255, 0), (0, 255, 0)]

# MediaPipe el takibi modülü
mp_hands = mp.solutions.hands
hands = mp_hands.Hands(min_detection_confidence=0.5, min_tracking_confidence=0.5)
mp_draw = mp.solutions.drawing_utils

# Kamera başlatma
cap = cv2.VideoCapture(0)  # Kamera görüntüsü için (0 numaralı kamera)

# Kamera görüntüsü için boyut
camera_width, camera_height = 200, 150

# Renkler
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
RED = (255, 0, 0)
GRAY = (150, 150, 150)
YELLOW = (255, 255, 0)
GREEN = (0, 255, 0)
BLUE = (0, 0, 255)

# Skor ve oyun durumu
score = 0
font = pygame.font.Font(None, 36)
game_over = False
start_time = pygame.time.get_ticks()

def get_hand_angle(hand_landmarks, frame_width):
    """Elin açısını hesapla - geliştirilmiş versiyon"""
    # Bilek pozisyonu
    wrist = hand_landmarks.landmark[0]
    wrist_x = wrist.x * frame_width
    wrist_y = wrist.y * HEIGHT
    
    # Avuç içi merkezi (daha stabil kontrol için)
    palm_center_x = 0
    palm_center_y = 0
    palm_points = [0, 1, 5, 9, 13, 17]  # Bilek ve parmak kökü noktaları
    
    for point in palm_points:
        palm_center_x += hand_landmarks.landmark[point].x * frame_width
        palm_center_y += hand_landmarks.landmark[point].y * HEIGHT
    
    palm_center_x /= len(palm_points)
    palm_center_y /= len(palm_points)
    
    # Avuç içi yönü (avuç içi merkezi ile bilek arasındaki açı)
    angle = math.atan2(palm_center_y - wrist_y, palm_center_x - wrist_x)
    degrees = math.degrees(angle)
    
    # Elin yatay durumunu tespit et
    thumb_tip = hand_landmarks.landmark[4]  # Başparmak ucu
    pinky_tip = hand_landmarks.landmark[20]  # Serçe parmak ucu
    
    thumb_y = thumb_tip.y * HEIGHT
    pinky_y = pinky_tip.y * HEIGHT
    
    # Başparmak serçe parmaktan yukarıdaysa el sağa yatık, aşağıdaysa sola yatık
    hand_tilt = thumb_y - pinky_y
    
    return degrees, hand_tilt

def draw_road():
    """Hareket eden yol ve şerit çizgileri çiz - daha gerçekçi"""
    # Asfalt rengi
    screen.fill((80, 80, 80))  # Koyu gri asfalt
    
    # Yol kenarları (yeşil alanlar)
    pygame.draw.rect(screen, (50, 120, 50), (0, 0, lane_width // 2, HEIGHT))  # Sol kenar
    pygame.draw.rect(screen, (50, 120, 50), (WIDTH - lane_width // 2, 0, lane_width // 2, HEIGHT))  # Sağ kenar
    
    # Yol kenar çizgileri (beyaz)
    pygame.draw.rect(screen, WHITE, (lane_width // 2 - 5, 0, 5, HEIGHT))
    pygame.draw.rect(screen, WHITE, (WIDTH - lane_width // 2, 0, 5, HEIGHT))
    
    # Şerit çizgileri (kesikli)
    for mark in road_marks:
        y = (mark + road_y) % HEIGHT
        # Orta şerit çizgisi
        pygame.draw.rect(screen, YELLOW, (WIDTH // 2 - 5, y, 10, 30))
        # Diğer şerit çizgileri
        pygame.draw.rect(screen, WHITE, (WIDTH // 4 - 2, y, 4, 30))
        pygame.draw.rect(screen, WHITE, (WIDTH * 3 // 4 - 2, y, 4, 30))

def draw_car(surface, x, y, width, height, color, is_player=False, angle=0):
    """Araba çiz (basit araba şekli)"""
    # Araba şeklini oluştur
    car_surface = pygame.Surface((width + 20, height + 20), pygame.SRCALPHA)
    car_surface.fill((0, 0, 0, 0))  # Şeffaf arka plan
    
    # Araba merkezi
    center_x = (width + 20) // 2
    center_y = (height + 20) // 2
    
    if is_player:
        # Oyuncu arabası (daha detaylı)
        # Gövde
        pygame.draw.rect(car_surface, color, 
                        (10, 10, width, height), 
                        border_radius=8)
        
        # Ön cam
        windshield_width = width * 0.8
        windshield_height = height * 0.3
        windshield_x = 10 + (width - windshield_width) / 2
        windshield_y = 10 + height * 0.15
        pygame.draw.rect(car_surface, (150, 230, 255), 
                        (windshield_x, windshield_y, windshield_width, windshield_height),
                        border_radius=4)
        
        # Farlar (ön tarafta - yukarı gidiyor)
        light_radius = width // 8
        pygame.draw.circle(car_surface, (255, 255, 200), 
                          (10 + width//4, 10 + light_radius), light_radius)
        pygame.draw.circle(car_surface, (255, 255, 200), 
                          (10 + width*3//4, 10 + light_radius), light_radius)
        
        # Arka stop lambaları
        stop_light_radius = width // 10
        pygame.draw.circle(car_surface, (255, 50, 50), 
                          (10 + width//4, 10 + height - stop_light_radius), stop_light_radius)
        pygame.draw.circle(car_surface, (255, 50, 50), 
                          (10 + width*3//4, 10 + height - stop_light_radius), stop_light_radius)
        
        # Tekerlekler
        wheel_width = width // 5
        wheel_height = height // 8
        # Sol tekerlekler
        pygame.draw.rect(car_surface, BLACK, 
                        (10 - wheel_width//3, 10 + height//4, wheel_width, wheel_height))
        pygame.draw.rect(car_surface, BLACK, 
                        (10 - wheel_width//3, 10 + height*3//4 - wheel_height, wheel_width, wheel_height))
        # Sağ tekerlekler
        pygame.draw.rect(car_surface, BLACK, 
                        (10 + width - wheel_width*2//3, 10 + height//4, wheel_width, wheel_height))
        pygame.draw.rect(car_surface, BLACK, 
                        (10 + width - wheel_width*2//3, 10 + height*3//4 - wheel_height, wheel_width, wheel_height))
    else:
        # Düşman arabası (daha basit)
        pygame.draw.rect(car_surface, color, 
                        (10, 10, width, height), 
                        border_radius=8)
        
        # Ön cam (düşman arabalar aşağı doğru hareket ediyor)
        windshield_width = width * 0.7
        windshield_height = height * 0.25
        windshield_x = 10 + (width - windshield_width) / 2
        windshield_y = 10 + height * 0.6  # Camı aşağıya doğru kaydırdık
        pygame.draw.rect(car_surface, (100, 100, 100), 
                        (windshield_x, windshield_y, windshield_width, windshield_height),
                        border_radius=3)
        
        # Ön farlar (aşağıda - aşağı doğru hareket ediyor)
        light_width = width // 5
        light_height = height // 15
        pygame.draw.rect(car_surface, (255, 255, 200), 
                        (10 + width//5, 10 + height - light_height*2, light_width, light_height))
        pygame.draw.rect(car_surface, (255, 255, 200), 
                        (10 + width*3//5, 10 + height - light_height*2, light_width, light_height))
        
        # Arka stop lambaları (yukarıda)
        pygame.draw.rect(car_surface, (255, 50, 50), 
                        (10 + width//5, 10 + light_height, light_width, light_height))
        pygame.draw.rect(car_surface, (255, 50, 50), 
                        (10 + width*3//5, 10 + light_height, light_width, light_height))
    
    # Arabayı döndür
    if angle != 0:
        rotated_car = pygame.transform.rotate(car_surface, angle)
        # Döndürülmüş yüzeyin merkezi değişir, bunu düzeltmek için yeni konum hesapla
        new_rect = rotated_car.get_rect(center=(center_x, center_y))
        # Döndürülmüş arabayı çiz
        surface.blit(rotated_car, (x - (new_rect.width - width) // 2, y - (new_rect.height - height) // 2))
    else:
        # Düz arabayı çiz
        surface.blit(car_surface, (x - 10, y - 10))

def spawn_enemy():
    """Rastgele düşman araba oluştur - yol sınırları içinde"""
    # Yol sınırları içinde kalacak şekilde şerit hesapla
    min_x = lane_width // 2  # Sol yol sınırı
    max_x = WIDTH - lane_width // 2 - enemy_width  # Sağ yol sınırı
    
    # Rastgele x pozisyonu (yol sınırları içinde)
    enemy_x = random.randint(min_x, max_x)
    
    # Rastgele renk seç
    color = random.choice(enemy_colors)
    
    enemies.append([enemy_x, -enemy_height, color])

# Oyun yeniden başlatma fonksiyonu
def reset_game():
    global car_x, car_y, enemies, score, road_y, enemy_speed, road_speed, game_over, start_time
    car_x = WIDTH // 2 - car_width // 2
    car_y = HEIGHT - car_height - 20
    enemies = []
    score = 0
    road_y = 0
    enemy_speed = base_enemy_speed
    road_speed = 5
    game_over = False
    start_time = pygame.time.get_ticks()

# Bitiş menüsü çizme fonksiyonu
def draw_game_over_menu():
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 180))  # Yarı saydam siyah arka plan
    screen.blit(overlay, (0, 0))
    
    # Oyun bitti yazısı
    game_over_text = font.render("OYUN BİTTİ!", True, RED)
    screen.blit(game_over_text, (WIDTH//2 - game_over_text.get_width()//2, HEIGHT//2 - 50))
    
    # Skor
    final_score_text = font.render(f"Skor: {score}", True, WHITE)
    screen.blit(final_score_text, (WIDTH//2 - final_score_text.get_width()//2, HEIGHT//2))
    
    # Yeniden başlatma talimatı
    restart_text = font.render("Yeniden başlatmak için BOŞLUK tuşuna basın", True, YELLOW)
    screen.blit(restart_text, (WIDTH//2 - restart_text.get_width()//2, HEIGHT//2 + 50))

# Oyun döngüsü
running = True
clock = pygame.time.Clock()
engine_sound.play(-1)  # Motor sesi döngüde çalsın

while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_SPACE and game_over:
                reset_game()  # Boşluk tuşuna basılırsa oyunu yeniden başlat

    # Kameradan görüntü al
    success, frame = cap.read()
    if not success:
        print("Kameradan görüntü alınamıyor!")
        break

    frame = cv2.flip(frame, 1)  # Ayna görüntüsü
    
    # El tespiti yap
    # RGB'ye dönüştür (MediaPipe RGB formatında çalışır)
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    
    # MediaPipe ile el tespiti
    results = hands.process(rgb_frame)
    
    hand_tilt = None
    angle = None
    
    # El tespit edildiyse
    if results.multi_hand_landmarks:
        hand_landmarks = results.multi_hand_landmarks[0]  # İlk eli al
        
        # El pozisyonunu çiz
        mp_draw.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)
        
        # El açısını ve yatıklığını hesapla
        angle, hand_tilt = get_hand_angle(hand_landmarks, frame.shape[1])
    
    # El takibi ile yönlendirme
    direction = 0
    if hand_tilt is not None:
        # El yatıklığına göre yön belirleme (daha hassas kontrol)
        tilt_threshold = 50  # Eşik değeri - piksel cinsinden
        
        # El pozisyonuna göre yön belirleme
        if abs(hand_tilt) < tilt_threshold:
            direction = 0
            car_angle = 0  # Araba düz görünsün
        elif hand_tilt > tilt_threshold:
            direction = -1  # Sol (el sağa eğilince araba sola)
            car_angle = 15  # Araba sola dönük görünsün
        elif hand_tilt < -tilt_threshold:
            direction = 1   # Sağ (el sola eğilince araba sağa)
            car_angle = -15  # Araba sağa dönük görünsün
        else:
            direction = 0
            car_angle = 0    # Araba düz görünsün
            
        # Ekrana el pozisyon değerini göster (debug için)
        cv2.putText(frame, f"Tilt: {hand_tilt}", (10, 70), 
                   cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)

    # Arabayı hareket ettir
    car_x += direction * car_speed
    if car_x < 0:
        car_x = 0
    elif car_x > WIDTH - car_width:
        car_x = WIDTH - car_width

    # Yol hareketi
    road_y += road_speed
    if road_y >= HEIGHT + 200:
        road_y = 0

    # Düşman arabaları oluştur
    spawn_timer += 1
    if spawn_timer > 60:  # Her 60 frame'de bir düşman çıkar
        spawn_enemy()
        spawn_timer = 0

    # Düşman arabaları hareket ettir ve çarpışma kontrolü yap
    car_rect = pygame.Rect(car_x, car_y, car_width, car_height)
    for enemy in enemies[:]:
        enemy[1] += enemy_speed
        enemy_rect = pygame.Rect(enemy[0], enemy[1], enemy_width, enemy_height)
        
        # Çarpışma kontrolü
        if car_rect.colliderect(enemy_rect) and not game_over:
            crash_sound.play()
            game_over = True
            print(f"Oyun Bitti! Skor: {score}")

        # Ekran dışına çıkan düşmanları sil
        if enemy[1] > HEIGHT:
            enemies.remove(enemy)
            if not game_over:
                score += 10
                # Oyun zorlaşsın - her 50 puanda hız artsın
                if score % 50 == 0 and enemy_speed < 20:
                    enemy_speed += 0.5
                    road_speed = 5 + (enemy_speed - base_enemy_speed) * 0.8  # Yol hızı da artsın

    # Yol işaretlerini güncelle
    for i in range(len(road_marks)):
        road_marks[i] = (road_marks[i] + road_speed) % HEIGHT
    
    # Ekranı çiz
    draw_road()  # Yol ve şeritler
    
    # Oyuncu arabasını çiz
    draw_car(screen, car_x, car_y, car_width, car_height, GREEN, is_player=True, angle=car_angle)

    # Düşman arabalarını çiz
    for enemy in enemies:
        draw_car(screen, enemy[0], enemy[1], enemy_width, enemy_height, enemy[2])

    # Skoru ve geçen süreyi göster
    score_text = font.render(f"Skor: {score}", True, WHITE)
    screen.blit(score_text, (10, 10))
    
    if not game_over:
        elapsed_time = (pygame.time.get_ticks() - start_time) // 1000  # Saniye cinsinden
        time_text = font.render(f"Süre: {elapsed_time} sn", True, WHITE)
        screen.blit(time_text, (10, 50))
    
    # Oyun bittiyse menüyü göster
    if game_over:
        draw_game_over_menu()

    pygame.display.flip()

    # Kamera görüntüsünü yeniden boyutlandır ve oyun ekranına ekle
    if frame is not None and frame.size > 0:
        # Kamera görüntüsünü yeniden boyutlandır
        small_frame = cv2.resize(frame, (camera_width, camera_height))
        # BGR'den RGB'ye dönüştür
        small_frame_rgb = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)
        # Pygame yüzeyine dönüştür
        camera_surface = pygame.surfarray.make_surface(small_frame_rgb.swapaxes(0, 1))
        # Oyun ekranının sağ üst köşesine yerleştir
        screen.blit(camera_surface, (WIDTH - camera_width - 10, 10))
    
    # Kamera penceresini gösterme (artık oyun ekranında gösteriliyor)
    # cv2.imshow("Hand Tracking", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        running = False

    clock.tick(60)

# Temizlik
cap.release()
cv2.destroyAllWindows()
pygame.quit()