---
layout: default
title: "Football Fixtures Articles"
description: "Daily football fixtures articles from Score808 Livescore: today's matches, kick-off times and featured games from leagues around the world."
permalink: /articles/
---

# Articles

Daily football fixtures articles, newest first. For scores updating in
real time, open the [live scores board]({{ '/' | relative_url }}).

<ul class="post-list">
{% for post in site.posts %}
  <li>
    <h2><a href="{{ post.url | relative_url }}">{{ post.title }}</a></h2>
    <p class="post-meta">{{ post.date | date: "%d %B %Y" }}</p>
    {% if post.description %}<p class="post-excerpt">{{ post.description }}</p>{% endif %}
  </li>
{% endfor %}
</ul>
