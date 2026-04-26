# Define your item pipelines here
#
# Don't forget to add your pipeline to the ITEM_PIPELINES setting
# See: https://docs.scrapy.org/en/latest/topics/item-pipeline.html


# useful for handling different item types with a single interface
from itemadapter import ItemAdapter
import os
import time
import json
from groq import Groq
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class BaseusPipeline:
    def open_spider(self, spider):
        self.price_file = open("price_history.jl", "a")
        self.seen_products = set()

    def process_item(self, item, spider):

        # 1. CLEAN PRICE
        item["price"] = self.to_float(item.get("price"))
        item["old_price"] = self.to_float(item.get("old_price"))

        # 2. CLEAN RATING
        item["rating"] = self.to_float(item.get("rating"))

        # 3. CLEAN REVIEW COUNT
        item["review_count"] = self.to_int(item.get("review_count"))

        # 4. CLEAN DESCRIPTION
        if item.get("description"):
            item["description"] = [d.strip() for d in item["description"] if d.strip()]

        # 5. EXTRACT FEATURES USING LLM
        item["features"] = self.extract_features_llm(item.get("description", []))

        ## price tracting part
        #  ADD DATE
        item["date"] = datetime.now().strftime("%Y-%m-%d")
        #  CREATE UNIQUE KEY (product_id + date)
        key = (item.get("product_id"), item.get("date"))

        #  CREATE PRICE RECORD
        price_record = {
            "product_id": item.get("product_id"),
            "title": item.get("title"),
            "date": item["date"],
            "price": item.get("price"),
            "old_price": item.get("old_price"),
        }

        # SAVE ONLY ONCE PER DAY PER PRODUCT
        if key not in self.seen_products:
            self.price_file.write(json.dumps(price_record) + "\n")
            self.seen_products.add(key)

        return item

    # -------------------------
    # HELPERS
    # -------------------------
    def to_float(self, value):
        try:
            return float(value)
        except:
            return None

    def to_int(self, value):
        try:
            return int(value)
        except:
            return None

    def extract_features_llm(self,description):

        client =  Groq(api_key=os.getenv("GROQ_API_KEY"))

        text = "\n".join(description)

        prompt = f"""
        Extract product features from the text.

        Return ONLY JSON:
        {{
        "battery_hours": number or null,
        "bluetooth_version": number or null,
        "noise_cancellation_db": number or null,
        "charging_time_hours": number or null,
        "earbuds_battery_mah": number or null,
        "case_battery_mah": number or null
        }}

        Text:
        {text}
        """

        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": "You are a data extraction assistant."},
                {"role": "user", "content": prompt},
            ],
            temperature=0,
        )

        output = response.choices[0].message.content
        time.sleep(3)

        try:
            return json.loads(output)
        except:
            return {"raw": output}

    def close_spider(self, spider):
        self.price_file.close()
