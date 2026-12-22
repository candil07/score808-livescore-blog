---
layout: default
title: "Football Fixtures Articles"
description: "Daily football fixtures articles from Tigoals Livescore: today's matches, kick-off times and featured games from leagues around the world. Updated every morning."
permalink: /articles/
---

# Articles

Daily football fixtures articles, newest first — updated every morning
at 06.00 WIB. For scores updating in real time, open the
[live scores board]({{ '/' | relative_url }}).

{% assign latest = site.posts | where_exp: "p", "p.image" | first %}
{% if latest %}
<section class="latest-article" aria-label="Latest article">
  <a class="latest-thumb" href="{{ latest.url | relative_url }}"><img src="{{ latest.image | relative_url }}" alt="{{ latest.image_alt | default: latest.title | escape }}" width="1200" height="630" loading="eager" fetchpriority="high"></a>
  <div class="latest-body">
    <p class="eyebrow">Latest article · {{ latest.date | date: "%d %B %Y" }}</p>
    <h2><a href="{{ latest.url | relative_url }}">{{ latest.title }}</a></h2>
    {% if latest.description %}<p>{{ latest.description }}</p>{% endif %}
    <a class="btn btn-primary" href="{{ latest.url | relative_url }}">Read Article →</a>
  </div>
</section>
{% endif %}

{% assign sorted_posts = site.posts | sort: "date" | reverse %}
<ul class="post-list">
{% for post in sorted_posts %}
  {% if latest and post.url == latest.url %}{% continue %}{% endif %}
  <li>
    {% assign thumb = post.image | default: latest.image %}
    {% if thumb %}<a class="post-thumb" href="{{ post.url | relative_url }}"><img src="{{ thumb | relative_url }}" alt="{{ post.image_alt | default: post.title | escape }}" width="1200" height="630" loading="lazy"></a>{% endif %}
    <div class="post-body">
      <h2><a href="{{ post.url | relative_url }}">{{ post.title }}</a></h2>
      <p class="post-meta">{{ post.date | date: "%d %B %Y" }}{% if post.categories %} &middot; {{ post.categories | join: ", " }}{% endif %}</p>
      {% if post.description %}<p class="post-excerpt">{{ post.description }}</p>{% endif %}
    </div>
  </li>
{% endfor %}
</ul>

<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Blog",
  "name": "Tigoals Livescore Articles",
  "url": {{ "/articles/" | absolute_url | jsonify }},
  "inLanguage": "en",
  "description": "Daily football fixtures articles from Tigoals Livescore, updated every morning.",
  "publisher": { "@id": {{ "/" | absolute_url | append: "#organization" | jsonify }} },
  "blogPost": [
    {% for post in sorted_posts limit: 10 %}
    {
      "@type": "BlogPosting",
      "headline": {{ post.title | jsonify }},
      "url": {{ post.url | absolute_url | jsonify }},
      "datePublished": {{ post.date | date_to_xmlschema | jsonify }},
      "dateModified": {{ post.date | date_to_xmlschema | jsonify }}{% if post.image %},
      "image": [{{ post.image | absolute_url | jsonify }}]{% endif %}
    }{% unless forloop.last %},{% endunless %}
    {% endfor %}
  ]
}
</script>
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "BreadcrumbList",
  "itemListElement": [
    { "@type": "ListItem", "position": 1, "name": "Tigoals Livescore", "item": {{ "/" | absolute_url | jsonify }} },
    { "@type": "ListItem", "position": 2, "name": "Articles", "item": {{ "/articles/" | absolute_url | jsonify }} }
  ]
}
</script>
