-- Add SEO focus keyword and tags columns to blog_post
ALTER TABLE blog_post ADD COLUMN IF NOT EXISTS focus_keyword VARCHAR(150);
ALTER TABLE blog_post ADD COLUMN IF NOT EXISTS tags VARCHAR(255);
