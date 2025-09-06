import time
import re
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, NoSuchElementException

# Configuration
TICKETMASTER_URL = "https://www.ticketmaster.com/event/3A0062A1D650E089"
GAMETIME_URL = "https://gametime.co/concert/lorde-tickets/9-17-2025-austin-tx-moody-center-atx/events/681ce056f35ccd8b241e9ade?queryId=bd961d37aa191f67b7346ed5812d40e3&resultPosition=1&searchIndex=events_analytics"
STUBHUB_URL = "https://www.stubhub.com/lorde-austin-tickets-9-17-2025/event/158207398/?qid=5f777427-3478-406e-b482-73407148ee65&index=stubhub&ut=bf3185d40aac44dad9d9f68d423ecac7f09ee2df&agqi=5f777427-3478-406e-b482-73407148ee65&agi=stubhub&agut=bf3185d40aac44dad9d9f68d423ecac7f09ee2df"
MAX_PRICE = 200
CHECK_INTERVAL = 30  # seconds

# Import email config
try:
    from email_config import EMAIL_CONFIG
except ImportError:
    print("❌ Please create email_config.py with your email settings")
    EMAIL_CONFIG = None

def send_notification(subject, message):
    """Send email notification"""
    if not EMAIL_CONFIG:
        print("❌ Email not configured - skipping notification")
        return
        
    try:
        msg = MIMEMultipart()
        msg['From'] = EMAIL_CONFIG['email']
        msg['To'] = EMAIL_CONFIG['to_email']
        msg['Subject'] = subject
        
        msg.attach(MIMEText(message, 'plain'))
        
        server = smtplib.SMTP(EMAIL_CONFIG['smtp_server'], EMAIL_CONFIG['smtp_port'])
        server.starttls()
        server.login(EMAIL_CONFIG['email'], EMAIL_CONFIG['password'])
        text = msg.as_string()
        server.sendmail(EMAIL_CONFIG['email'], EMAIL_CONFIG['to_email'], text)
        server.quit()
        print(f"📧 Email sent: {subject}")
    except Exception as e:
        print(f"❌ Email failed: {e}")

def setup_driver():
    """Setup Chrome driver with options"""
    chrome_options = Options()
    chrome_options.add_argument("--headless")  # Run headless
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    chrome_options.add_experimental_option('useAutomationExtension', False)
    
    driver = webdriver.Chrome(options=chrome_options)
    driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
    return driver

def check_ticketmaster():
    """Check Ticketmaster for PIT tickets"""
    driver = setup_driver()
    
    try:
        driver.get(TICKETMASTER_URL)
        
        wait = WebDriverWait(driver, 10)
        wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
        time.sleep(5)
        
        # Accept modal
        try:
            accept_button = driver.find_element(By.CSS_SELECTOR, '[data-bdd="accept-modal-accept-button"]')
            if accept_button.is_displayed():
                accept_button.click()
                time.sleep(3)
        except:
            pass
        
        # Click PIT section
        try:
            pit_section = driver.find_element(By.CSS_SELECTOR, '[data-section-id="s_408"]')
            pit_section.click()
            time.sleep(3)
        except Exception as e:
            print(f"❌ Could not click PIT section on Ticketmaster: {e}")
            return []
        
        results = []
        
        # Check 2 tickets first
        time.sleep(2)
        
        try:
            listing_prices = driver.find_elements(By.CSS_SELECTOR, '[data-bdd="listing-price"]')
            for elem in listing_prices:
                text = elem.text
                price_match = re.search(r'\$(\d+(?:,\d{3})*(?:\.\d{2})?)', text)
                if price_match:
                    price_str = price_match.group(1).replace(",", "")
                    price = float(price_str)
                    
                    # Check if it's resale
                    is_resale = "resale" in text.lower() or "verified resale" in text.lower()
                    
                    if price <= MAX_PRICE:
                        results.append({
                            'quantity': 2,
                            'price': price,
                            'is_resale': is_resale,
                            'text': text,
                            'source': 'Ticketmaster'
                        })
        except:
            pass
        
        # Check 1 ticket
        try:
            decrease_btn = driver.find_element(By.CSS_SELECTOR, "button[data-bdd='decrease-quantity']")
            if decrease_btn.is_displayed():
                decrease_btn.click()
                time.sleep(2)
                
                listing_prices = driver.find_elements(By.CSS_SELECTOR, '[data-bdd="listing-price"]')
                for elem in listing_prices:
                    text = elem.text
                    price_match = re.search(r'\$(\d+(?:,\d{3})*(?:\.\d{2})?)', text)
                    if price_match:
                        price_str = price_match.group(1).replace(",", "")
                        price = float(price_str)
                        
                        # Check if it's resale
                        is_resale = "resale" in text.lower() or "verified resale" in text.lower()
                        
                        if price <= MAX_PRICE:
                            results.append({
                                'quantity': 1,
                                'price': price,
                                'is_resale': is_resale,
                                'text': text,
                                'source': 'Ticketmaster'
                            })
        except:
            pass
        
        return results
        
    except Exception as e:
        print(f"❌ Error checking Ticketmaster: {e}")
        return []
    finally:
        driver.quit()

def check_gametime():
    """Check Gametime for PIT tickets"""
    driver = setup_driver()
    
    try:
        driver.get(GAMETIME_URL)
        
        wait = WebDriverWait(driver, 10)
        wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
        time.sleep(5)
        
        results = []
        
        # Look for PIT ticket listings
        listing_cards = driver.find_elements(By.CSS_SELECTOR, '[data-testid^="listing-card"]')
        
        for card in listing_cards:
            try:
                # Check if this is a PIT ticket
                section_name = card.find_element(By.CSS_SELECTOR, '.pages-Event-components-ListingCard-ListingCard-module__section-name')
                section_text = section_name.text.strip()
                
                if 'pit' in section_text.lower():
                    # Get price
                    price_element = card.find_element(By.CSS_SELECTOR, '.pages-Event-components-ListingCard-ListingCard-module__price-info span')
                    price_text = price_element.text.strip()
                    
                    # Extract price number
                    price_match = re.search(r'\$(\d+(?:,\d{3})*(?:\.\d{2})?)', price_text)
                    if price_match:
                        price_str = price_match.group(1).replace(",", "")
                        price = float(price_str)
                        
                        # Get seat details
                        seat_details = card.find_element(By.CSS_SELECTOR, '.pages-Event-components-ListingCard-ListingCard-module__seat-details-row')
                        seat_text = seat_details.text.strip()
                        
                        if price <= MAX_PRICE:
                            results.append({
                                'quantity': 1,
                                'price': price,
                                'is_resale': False,  # Gametime is typically resale but we'll treat as available
                                'text': f"{section_text} - {seat_text} - {price_text}",
                                'source': 'Gametime'
                            })
                        
            except Exception as e:
                continue
        
        return results
        
    except Exception as e:
        print(f"❌ Error checking Gametime: {e}")
        return []
    finally:
        driver.quit()

def main():
    """Main monitoring loop"""
    print("=" * 50)
    print(f"Target: PIT tickets under ${MAX_PRICE}")
    print(f"Check interval: {CHECK_INTERVAL} seconds")
    print("Checking: Ticketmaster + Gametime")
    print("=" * 50)
    
    while True:
        try:
            print("🔍 Checking Ticketmaster...")
            tm_results = check_ticketmaster()
            
            print("🔍 Checking Gametime...")
            gt_results = check_gametime()
            
            all_results = tm_results + gt_results
            
            if all_results:
                print(f"\n🎉 FOUND {len(all_results)} PIT TICKET(S)!")
                
                for ticket in all_results:
                    print(f"  {ticket['quantity']} ticket(s): ${ticket['price']:.2f} - {ticket['source']}")
                
                # Send notification
                subject = f"🎫 PIT TICKETS FOUND - ${min(t['price'] for t in all_results):.2f}"
                message = "PIT tickets found:\n\n"
                for ticket in all_results:
                    message += f"• {ticket['quantity']} ticket(s): ${ticket['price']:.2f} - {ticket['source']}\n"
                message += f"\nTicketmaster: {TICKETMASTER_URL}\n"
                message += f"Gametime: {GAMETIME_URL}\n"
                send_notification(subject, message)
                
                # Stop monitoring once we find tickets
                print("\n✅ PIT tickets found! Stopping monitor.")
                return True
            else:
                print("⏳ No PIT tickets under target price found")
            
            time.sleep(CHECK_INTERVAL)
            
        except KeyboardInterrupt:
            print("\n🛑 Monitor stopped by user")
            break
        except Exception as e:
            print(f"❌ Error in main loop: {e}")
            time.sleep(CHECK_INTERVAL)

if __name__ == "__main__":
    main()
