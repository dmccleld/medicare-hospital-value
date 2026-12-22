{% docs ccn %}
CMS Certification Number: the 6-character ID CMS assigns each hospital.
Stored as text so leading zeros are kept. The join key between hospitals and DRG prices.
{% enddocs %}

{% docs overall_star_rating %}
CMS overall star rating, 1 to 5. Null where CMS reports "Not Available" (too few measures to rate).
{% enddocs %}

{% docs drg_code %}
Three-digit MS-DRG (Medicare Severity Diagnosis Related Group) code: the diagnosis group Medicare pays a stay under.
Stored as text.
{% enddocs %}

{% docs price_index %}
What Medicare actually paid this hospital, relative to what the same mix of DRGs costs nationally.
Sum of (hospital avg total payment x discharges) / sum of (national avg payment for that DRG x discharges).
1.00 = national average; 0.90 = 10% cheaper; 1.15 = 15% more expensive. Weighting by the hospital's own
case mix means a hospital is not penalized for treating expensive conditions.
{% enddocs %}

{% docs is_reliable_volume %}
True when the hospital has at least 100 Medicare discharges across its reported DRGs.
Below that, the price index is too noisy to segment on.
{% enddocs %}
