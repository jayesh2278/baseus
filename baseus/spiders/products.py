import scrapy
import re
import json
from datetime import datetime

class ProductsSpider(scrapy.Spider):
    name = "products"
    start_urls = ["https://baseus.my/collection/audios?page=1&limit=100"]

    def parse(self, response):
        product_urls = response.xpath(
            './/div[@class="product-content"]/a/@href'
        ).getall()

        for url in product_urls:
            yield response.follow(url, self.parse_product)

    def parse_product(self, response):
        title = response.xpath(
            './/div[@class="product-details-content marketplace"]//h3/a/text()'
        ).get()
        if title:
            t = title.lower()
            if "wired" in t or "headphones" in t:
                return

        price = response.xpath('.//span[@class="new-price"]/text()').getall()

        old_price = response.xpath('.//div[@class="old-price"]/text()').getall()

        colour = response.xpath(
            './/div[@class="product-size-wrapper"]/ul/li/a//text()'
        ).getall()

        description = response.xpath('.//div[@class="fr-view"]/p/text()').getall()

        # 👉 Get image URL
        id_url = response.xpath('.//meta[@property="og:image"]/@content').get()

        # 👉 Extract product_id
        product_id = None
        if id_url:
            match = re.search(r"product-(\d+)", id_url)
            if match:
                product_id = match.group(1)

        if not product_id:
            return

        review_count = re.search(r"\\\"rating_count\\\":([0-9]+)", response.text)
        if review_count:
            review_count = review_count.group(1)

        rating = re.search(r'\"rating\\\":\\\"([0-9.]+)\\\"',response.text)
        if rating:
            rating = rating.group(1)

        review_url = f"https://inventoryapi2.sitegiant.io/api/v1/webstore/product_reviews/{product_id}?page=1&limit=100"
        self.headers =  {
            "accept-language": "en-IN,en-US;q=0.9,en;q=0.8,gu;q=0.7",
            "cache-control": "no-cache",
            "content-type": "application/json",
            "dnt": "1",
            "origin": "https://baseus.my",
        }
        yield scrapy.Request(
            url=review_url,
            callback=self.parse_reviews,
            headers=self.headers,
            meta={
                "product_id": product_id,
                "product_url": response.url,
                "title": title,
                "price": price[1],
                "old_price": old_price[1],
                "colour": colour,
                "description": description,
                "product_id": product_id,
                "reviews_data": [],
                "review_count": review_count,  # to be filled in parse_reviews
                "rating": rating,  
                "page": 1,
            },
        )

    def parse_reviews(self, response):
        main_data = json.loads(response.text)
        reviews = main_data.get("response").get("data")

        reviews_data = response.meta["reviews_data"]
        page = response.meta["page"]
        product_id = response.meta["product_id"]

        if reviews:
            for review in reviews:
                rating_dict = {}
                rating_dict['comment_rating'] = review.get("reviewable", {}).get("rating_star")
                comment = review.get("reviewable", {}).get("comment")
                rating_dict['comment'] = comment

                # 👉 keep only valid text comments
                if comment and comment.strip():
                    reviews_data.append(rating_dict)

            # 👉 next page
            next_page = page + 1
            next_url = f"https://inventoryapi2.sitegiant.io/api/v1/webstore/product_reviews/{product_id}?page={next_page}&limit=100"

            yield scrapy.Request(
                url=next_url,
                callback=self.parse_reviews,
                headers=self.headers,
                meta={**response.meta, "reviews_data": reviews_data, "page": next_page},
            )

        else:
            # ✅ Final output
            yield {
                "product_id": response.meta["product_id"],
                "product_url": response.meta["product_url"],
                "title": response.meta["title"],
                "price": response.meta["price"],
                "old_price": response.meta["old_price"],
                "colour": response.meta["colour"],
                "description": response.meta["description"],
                "review_count": response.meta["review_count"],
                "rating": response.meta["rating"],
                "reviews": reviews_data,
            }
