import pandas as pd
import time
import datetime
import os
from urllib.parse import quote

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import InvalidSessionIdException, WebDriverException
from webdriver_manager.chrome import ChromeDriverManager

import config


# ===============================
# Logging Function
# ===============================
def log(message):
    print(message)
    os.makedirs("logs", exist_ok=True)
    with open("logs/log.txt", "a", encoding="utf-8") as f:
        f.write(f"{datetime.datetime.now()} - {message}\n")


# ===============================
# Setup Chrome (Automation Profile)
# ===============================
def setup_driver():
    options = Options()

    profile_path = os.path.join(os.getcwd(), "chrome_profile")
    options.add_argument(f"--user-data-dir={profile_path}")

    options.add_argument("--start-maximized")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--remote-debugging-port=9222")

    # 🔥 Prevent Chrome from sleeping
    options.add_argument("--disable-backgrounding-occluded-windows")
    options.add_argument("--disable-renderer-backgrounding")
    options.add_argument("--disable-background-timer-throttling")

    driver = webdriver.Chrome(
        service=Service(ChromeDriverManager().install()),
        options=options
    )

    driver.get(config.WHATSAPP_WEB_URL)
    return driver


# ===============================
# Check Driver Alive
# ===============================
def is_driver_alive(driver):
    try:
        driver.title
        return True
    except:
        return False


# ===============================
# Restart Driver Safely
# ===============================
def restart_driver(driver):
    log("⚠ Browser session lost. Restarting driver...")
    try:
        driver.quit()
    except:
        pass

    new_driver = setup_driver()
    time.sleep(15)
    return new_driver


# ===============================
# Send WhatsApp Message
# ===============================
def send_whatsapp_message(driver, number, message):
    try:
        encoded_message = quote(message)

        url = f"https://web.whatsapp.com/send?phone={number}&text={encoded_message}"
        driver.get(url)

        wait = WebDriverWait(driver, 40)

        input_box = wait.until(
            EC.presence_of_element_located(
                (By.XPATH, '//div[@contenteditable="true"][@data-tab="10"]')
            )
        )

        time.sleep(2)

        input_box.click()
        time.sleep(1)

        input_box.send_keys(Keys.ENTER)

        log(f"✅ Message sent to {number}")
        time.sleep(3)

        return True

    except (InvalidSessionIdException, WebDriverException):
        raise  # Let scheduler handle restart

    except Exception as e:
        log(f"❌ Failed to send message to {number} - {str(e)}")
        return False


# ===============================
# Main Scheduler
# ===============================
def run_scheduler():
    driver = setup_driver()

    log("Waiting for WhatsApp Web login...")
    time.sleep(25)

    sent_tracker = set()

    while True:

        # 🔥 Auto recover if browser crashed
        if not is_driver_alive(driver):
            driver = restart_driver(driver)

        try:
            df = pd.read_excel(config.EXCEL_FILE_PATH)
            current_time = datetime.datetime.now().time()

            for index, row in df.iterrows():

                name = str(row["Name"]).strip()
                number = str(row["Receiver_Number"]).strip()
                number = number.replace(",", "").replace("+", "").replace(" ", "")
                message = str(row["Message"]).strip()

                if not number.isdigit():
                    log(f"❌ Invalid number for {name}: {number}")
                    continue

                time_cell = row["Time"]

                if isinstance(time_cell, datetime.datetime):
                    times = [time_cell.strftime("%H:%M")]
                else:
                    times = str(time_cell).split(",")

                for t in times:
                    t = t.strip()

                    try:
                        scheduled_time = datetime.datetime.strptime(t, "%H:%M").time()
                    except:
                        log(f"❌ Invalid time format for {name}: {t}")
                        continue

                    unique_key = f"{number}_{t}_{datetime.date.today()}"

                    if (
                        current_time.hour == scheduled_time.hour
                        and current_time.minute == scheduled_time.minute
                        and unique_key not in sent_tracker
                    ):
                        log(f"🚀 Sending message to {name} at {t}")

                        try:
                            success = send_whatsapp_message(driver, number, message)

                            if success:
                                sent_tracker.add(unique_key)

                        except (InvalidSessionIdException, WebDriverException):
                            driver = restart_driver(driver)
                            break  # retry next loop safely

            time.sleep(config.WAIT_CHECK_INTERVAL)

        except Exception as main_error:
            log(f"⚠ Scheduler error: {str(main_error)}")
            time.sleep(10)


# ===============================
# Start Program
# ===============================
if __name__ == "__main__":
    run_scheduler()