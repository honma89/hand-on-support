---
name: Bhutanese Youth Empowerment
colors:
  surface: '#f9f9f9'
  surface-dim: '#dadada'
  surface-bright: '#f9f9f9'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#f3f3f3'
  surface-container: '#eeeeee'
  surface-container-high: '#e8e8e8'
  surface-container-highest: '#e2e2e2'
  on-surface: '#1a1c1c'
  on-surface-variant: '#4e4632'
  inverse-surface: '#2f3131'
  inverse-on-surface: '#f1f1f1'
  outline: '#80765f'
  outline-variant: '#d2c5ab'
  surface-tint: '#745b00'
  primary: '#745b00'
  on-primary: '#ffffff'
  primary-container: '#ffcc00'
  on-primary-container: '#6f5700'
  inverse-primary: '#f1c100'
  secondary: '#a33e00'
  on-secondary: '#ffffff'
  secondary-container: '#fe6500'
  on-secondary-container: '#541d00'
  tertiary: '#006874'
  on-tertiary: '#ffffff'
  tertiary-container: '#00e7fe'
  on-tertiary-container: '#00646e'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#ffe08b'
  primary-fixed-dim: '#f1c100'
  on-primary-fixed: '#241a00'
  on-primary-fixed-variant: '#584400'
  secondary-fixed: '#ffdbcd'
  secondary-fixed-dim: '#ffb596'
  on-secondary-fixed: '#360f00'
  on-secondary-fixed-variant: '#7c2e00'
  tertiary-fixed: '#95f1ff'
  tertiary-fixed-dim: '#00daf0'
  on-tertiary-fixed: '#001f24'
  on-tertiary-fixed-variant: '#004f57'
  background: '#f9f9f9'
  on-background: '#1a1c1c'
  surface-variant: '#e2e2e2'
typography:
  display-lg:
    fontFamily: Montserrat
    fontSize: 48px
    fontWeight: '700'
    lineHeight: '1.1'
    letterSpacing: -0.02em
  headline-lg:
    fontFamily: Montserrat
    fontSize: 32px
    fontWeight: '700'
    lineHeight: '1.2'
  headline-lg-mobile:
    fontFamily: Montserrat
    fontSize: 28px
    fontWeight: '700'
    lineHeight: '1.2'
  headline-md:
    fontFamily: Montserrat
    fontSize: 24px
    fontWeight: '600'
    lineHeight: '1.3'
  body-lg:
    fontFamily: Inter
    fontSize: 18px
    fontWeight: '400'
    lineHeight: '1.6'
  body-md:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: '400'
    lineHeight: '1.5'
  label-md:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '600'
    lineHeight: '1.2'
rounded:
  sm: 0.25rem
  DEFAULT: 0.5rem
  md: 0.75rem
  lg: 1rem
  xl: 1.5rem
  full: 9999px
spacing:
  base: 8px
  xs: 4px
  sm: 12px
  md: 24px
  lg: 48px
  xl: 80px
  gutter: 24px
  margin-mobile: 16px
  margin-desktop: 64px
---

## Brand & Style
This design system captures the vibrant energy of Bhutanese youth activism, blending traditional warmth with modern digital efficiency. The style is defined as **Modern-Cultural Fusion**: it utilizes a minimalist foundation to allow the high-energy primary colors to breathe. 

The visual language emphasizes community and movement. Large whitespace represents the openness of the Himalayan landscape, while bold, rounded elements evoke a sense of friendliness and approachability. The emotional response is one of optimism, urgency, and grassroots reliability.

## Colors
The palette is rooted in the colors of the Bhutanese flag, reinterpreted for a digital-first youth organization. 
- **Warm Yellow (#FFCC00):** Used for primary actions and "moments of joy." It is the dominant brand color for high-level engagement.
- **Vibrant Orange (#FF6600):** Reserved for secondary CTAs, urgent announcements, and active status indicators.
- **Surface Neutrals:** A base of pure white (#FFFFFF) is used for primary containers, with Light Gray (#F9F9F9) used for background sectioning to maintain professional contrast and depth.

## Typography
The typographic hierarchy prioritizes clarity and character. **Montserrat** is used for all headings to provide a bold, geometric, and friendly presence. **Inter** handles all body copy and functional labels, chosen for its exceptional readability and neutral tone which balances the expressive headlines. 

For mobile devices, display and large headline sizes should scale down to ensure content remains above the fold, while body text remains consistent at 16px for accessibility.

## Layout & Spacing
The layout follows a **Fluid Grid** philosophy based on an 8px base unit. 
- **Desktop:** 12-column grid with 24px gutters and wide 64px margins to create a "contained" professional feel.
- **Mobile:** 4-column grid with 16px margins to maximize screen real estate.

Spacing should be generous. Use the `xl` (80px) unit to separate major content sections, creating the "airy" and "uncluttered" aesthetic required for a modern youth organization. Elements should rarely feel cramped; when in doubt, increase the whitespace.

## Elevation & Depth
To achieve a "modern and clean" feel, this design system uses **Ambient Shadows** and **Tonal Layers** rather than heavy borders.
- **Surface 0 (Background):** #F9F9F9.
- **Surface 1 (Cards/Modals):** #FFFFFF with a soft, diffused shadow.
- **Shadow Profile:** `0px 4px 20px rgba(0, 0, 0, 0.05)`. This creates a subtle lift that feels natural and non-intrusive.
- **Interactive States:** On hover, elements should lift slightly (shadow expands to `0px 8px 30px rgba(0, 0, 0, 0.08)`) to provide tactile feedback to the youthful user base.

## Shapes
The shape language is defined by **High Roundedness**. 
- **Components:** Standard buttons and input fields use a `0.5rem` (8px) radius.
- **Containers:** Informational cards and sections use a larger `1rem` (16px) or `1.5rem` (24px) radius to emphasize the "friendly" and "approachable" brand personality.
- **Media:** Images and video thumbnails should always be rounded to match the container radius.

## Components
- **Buttons:** Primary buttons use the Warm Yellow (#FFCC00) with black text for maximum contrast. Secondary buttons use a Vibrant Orange (#FF6600) outline. All buttons feature a 500ms transition on hover for a smooth, high-quality feel.
- **Cards:** Cards are white with the "Surface 1" shadow. Use a 24px internal padding (MD spacing) to ensure content doesn't feel crowded against the rounded edges.
- **Inputs:** Use Light Gray (#F9F9F9) backgrounds for input fields with a subtle 1px border that turns Warm Yellow on focus.
- **Chips/Labels:** Small, pill-shaped tags used for categories (e.g., "Volunteer", "Event"). These use 10% opacity versions of the primary/secondary colors with full-saturation text.
- **Icons:** Use thick-stroke (2px), rounded icons. The iconography should be "active"—showing people in motion or hands reaching out to reinforce the "Hand On Support" mission.
- **Progress Indicators:** Use the Vibrant Orange for progress bars to signify energy and completion.