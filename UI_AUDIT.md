# UI Audit Report — Classroom Finder System

**Audit Date:** 2026-11-01
**Scope:** Templates, CSS, and JavaScript (read-only analysis)

---

## 1. Base Layout, Navbar, and Footer

### File Paths
- **Base Layout:** `app/templates/layout/base.html`
- **Navbar:** Inline in `base.html` (lines 415-549)
- **Footer:** Inline in `base.html` (lines 581-596)

### How Pages Share Them
All pages extend `layout/base.html` using Jinja2 template inheritance:
```jinja
{% extends "layout/base.html" %}
```

Pages override these blocks:
- `{% block title %}` — Page title
- `{% block content %}` — Main content
- `{% block scripts %}` — Page-specific JavaScript

### Navbar Structure
- Responsive Bootstrap 5.3.3 navbar with hamburger menu on mobile
- Conditional navigation based on user role (student/teacher/admin)
- Left side: Brand logo + text, "Routine Search" link
- Right side: Role-specific links + user dropdown (when authenticated) or Login/Register buttons (when not)

### Footer Structure
- Simple horizontal footer with app name and feature tagline
- No navigation links or social media icons
- Uses flexbox for responsive layout

---

## 2. Design Tokens and CSS Architecture

### Location
All CSS is in a `<style>` block in `app/templates/layout/base.html` (lines 26-412).

**No separate CSS files exist** in `app/static/css/` (directory does not exist).

### Design Tokens (CSS Custom Properties)

**Defined at `:root` (lines 27-33):**
```css
--app-bg: #f5f7fb;
--app-text: #172033;
--app-muted: #6b7280;
--app-border: #e6eaf0;
--app-radius: 18px;
```

### Where Tokens ARE Used
- `body` background uses `var(--app-bg)` and `var(--app-text)`
- `.app-navbar` border uses `var(--app-border)`
- `.app-card`, `.feature-card`, `.hero-panel`, `.result-summary` use `var(--app-border)` and `var(--app-radius)`

### Where Tokens ARE NOT Used (Hardcoded Values)

#### Colors Hardcoded:
- **Blue (#0d6efd)**: Lines 40, 64, 79, 80, 107, 117, 217, 221, 237, 293, 327, 328, 336, 355, 356 — used for primary accent, buttons, badges
- **White (#fff)**: Lines 48, 65, 91, 161, 192, 298, 304, 318, 353, 371 — backgrounds
- **Borders (#e6eaf0, #cfe2ff, #e5e7eb)**: Lines 114, 154, 191, 236, 285, 303, 317, 335
- **Shadows (rgba values)**: Lines 94, 162, 261, 290, 320, 370
- **Text colors (#4b5563, #6b7280, #374151)**: Lines 74, 105, 168, 226, 243, 268, 294, 312, 325, 350, 367
- **Background tints/shades**: Lines 79 (#eef4ff), 116 (#eef4ff), 141 (#f9fafb), 239 (#f8fafc), 283 (#f3f4f6), 315 (#f9fafb), 332 (#f8fafc), 365 (#fbfcfd)

#### Spacing Hardcoded:
- Padding values: `.5rem`, `.6rem`, `.65rem`, `.8rem`, `1rem`, `1.2rem`, `1.5rem`, `2rem`, `2.5rem`, `3rem`, `4rem`, `4.5rem`, `5rem`
- Margin values scattered throughout without a scale
- Border radius: `8px`, `10px`, `12px`, `14px`, `16px`, `999px` (pill shapes)

#### Font Sizes Hardcoded:
- `.78rem`, `.82rem`, `.85rem`, `.88rem`, `.92rem`, `1rem`, `1.2rem`, `1.5rem`, `2.5rem`, `clamp()` values
- No type scale system

#### Recommendation:
Create a comprehensive design token system for:
- **Color palette** (primary, secondary, neutral, semantic colors with tints/shades)
- **Spacing scale** (0, 1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, etc.)
- **Typography scale** (xs, sm, base, lg, xl, 2xl, 3xl, etc.)
- **Border radius scale** (none, sm, md, lg, xl, full)
- **Shadow scale** (sm, md, lg, xl)

---

## 3. Page-by-Page Analysis

### 3.1 Home Page
**File:** `app/templates/main/home.html`

**What User Sees:**
- Hero section with eyebrow label, large heading, description, CTA buttons
- Feature grid showing 4 core features with icons
- Different layout for authenticated vs. unauthenticated users (side panel only for guests)

**Bootstrap Components:**
- Grid system (`.row`, `.col-md-6`, `.col-xl-3`)
- Buttons (`.btn`, `.btn-primary`, `.btn-lg`, `.btn-outline-primary`, `.btn-dark`)
- Icons (Bootstrap Icons)

**Top 3 Usability Problems (375px phone):**
1. **Hero title font size too large**: `clamp(2.5rem, 6vw, 4.8rem)` results in ~2.5rem (40px) on 375px, still quite large and could wrap awkwardly
2. **Feature cards stack**: 4 cards become single column, creating very long page scroll
3. **CTA buttons wrap separately**: Two large buttons in flex-wrap create visual disconnect when they stack

---

### 3.2 Login Page
**File:** `app/templates/auth/login.html`

**What User Sees:**
- Centered card with icon, heading, description
- Email and password fields
- "Remember me" checkbox
- Submit button (full width)
- Link to register page

**Bootstrap Components:**
- Card (`.card`, `.card-body`, `.border-0`, `.shadow-lg`)
- Form controls (`.form-control`, `.form-control-lg`, `.form-label`, `.form-check`)
- Grid (`.row`, `.col-lg-5`, `.col-md-7`)
- Button (`.btn-primary`, `.btn-lg`, `.d-grid`)

**Top 3 Usability Problems (375px phone):**
1. **No visual feedback on form errors except small red text**: Error messages (lines 42-46, 59-63) are `small` class with red text but no icons or prominent styling
2. **Icon size excessive on mobile**: `.display-3` icon creates unnecessarily large decoration that pushes content down
3. **Missing "forgot password" link**: No password recovery option visible

---

### 3.3 Register Page
**File:** `app/templates/auth/register.html`

**What User Sees:**
- Centered card wider than login
- Multiple form fields: full name, email, role dropdown, student fields (conditional), passwords
- Student academic fields in gray box with border
- JavaScript toggles student fields based on role selection
- Submit button and link to login

**Bootstrap Components:**
- Card, form controls, select (`.form-select`, `.form-select-lg`)
- Grid layout for batch/section (`.col-md-6`)
- Conditional styling (`.border`, `.rounded-3`, `.bg-light`)

**Top 3 Usability Problems (375px phone):**
1. **No visible validation errors in template**: Unlike login, register template shows no error rendering for form fields (no `{% for error in form.field.errors %}` blocks)
2. **Help text for teachers is important but easily missed**: Line 63-66 helper text about email reservation is small and could be overlooked
3. **Long form with no progress indicator**: 7+ fields on a single page feels overwhelming on mobile, especially with student fields visible

---

### 3.4 Student Dashboard
**File:** `app/templates/student/dashboard.html`

**What User Sees:**
- Header with title, user name, and semester badge
- Warning banner if profile incomplete
- "Next Class" card with time, room, status badge
- 3 feature cards in grid (My Routine, Search Classroom, Free Classroom)

**Bootstrap Components:**
- Cards (`.card`, `.border-0`, `.shadow-sm`)
- Badges (`.badge`, `.bg-primary`, `.bg-success`, `.badge.text-bg-light`)
- Alert (`.alert`, `.alert-warning`)
- Grid (`.row`, `.col-md-4`, `.g-4`)

**Top 3 Usability Problems (375px phone):**
1. **Next class card text wraps poorly**: Long course names + time + room on one line (lines 64-74) can wrap awkwardly on narrow screens
2. **Status badges without context**: "Ongoing now" and "Starts in X minutes" badges are helpful but color coding (green/blue) may not be sufficient for colorblind users
3. **Three action cards force long scroll**: All three cards stack, pushing content far down the page

---

### 3.5 My Routine (Student)
**File:** `app/templates/student/my_routine.html`

**What User Sees:**
- Header with semester badge
- Warning if profile incomplete or no semester
- 3 stat cards (Department, Batch/Section, Weekly Classes count)
- "Next Class" card
- Weekly accordion with 7 days (today expanded by default)
- Each day shows table of classes with status, time, course, faculty, room, type

**Bootstrap Components:**
- Accordion (`.accordion`, `.accordion-item`, `.accordion-button`, `.accordion-collapse`)
- Tables (`.table`, `.table-hover`, `.table-light`, `.align-middle`)
- Badges for status
- Cards for stats

**Top 3 Usability Problems (375px phone):**
1. **Table horizontal scrolling inevitable**: 6 columns (Status, Time, Course, Faculty, Room, Type) cannot fit on 375px width without scrolling
2. **Time column uses text-nowrap (line 248)**: Forces even more horizontal scroll
3. **Accordion "Today" badge not prominent enough**: Small badge (line 195-196) easy to miss when scanning collapsed days

---

### 3.6 Classroom Finder
**File:** `app/templates/student/classroom_finder.html`

**What User Sees:**
- Header with semester badge
- Search form with day, time, duration, room type filters
- "Use Now" button and quick time buttons (8 AM, 10 AM, 2 PM)
- Search results in two sections: FREE rooms (green cards) and OCCUPIED rooms (collapsed accordion with table)
- Unassigned classes warning section at bottom

**Bootstrap Components:**
- Form (`.form-control`, `.form-select`, `.form-label`)
- Grid layout for form fields (`.col-md-4`, `.col-lg-3`)
- Cards, accordions, tables
- Badges (`.badge.bg-success`, `.badge.bg-danger`)
- Buttons (quick time selection)

**Top 3 Usability Problems (375px phone):**
1. **Form fields stack into 4 rows**: Each filter becomes full width, creating tall form before any results
2. **Free room cards show excessive information**: Lines 213-313 pack room name, type, capacity, audience badges, time info, and status into one card — overwhelming on small screens
3. **"Room XXX will be free until HH:MM" text wraps awkwardly**: Lines 268-279 have long sentences that don't break well

---

### 3.7 Teacher Dashboard
**File:** `app/templates/teacher/dashboard.html`

**What User Sees:**
- Badge showing "Teacher" role
- Welcome message with name
- Warning if faculty account not linked
- Faculty profile card showing short name and full name
- Next class card
- Today's schedule table
- 2 action cards (My Routine, Classroom Finder)

**Bootstrap Components:**
- Cards, tables, badges, alerts
- Grid (`.col-md-6`)
- Badge (`.badge.bg-primary-subtle`)

**Top 3 Usability Problems (375px phone):**
1. **Today's schedule table has 4 columns**: Time, Course, Room, Students — will require horizontal scroll on narrow screens
2. **Student audience badges wrap unpredictably**: Lines 185-193 show multiple `badge` elements that can create uneven rows
3. **Two bottom cards stack**: Pushes "Classroom Finder" action far down

---

### 3.8 Public Routine Search
**File:** `app/templates/main/routine_search.html`

**What User Sees:**
- Page heading with eyebrow label and semester pill
- Toggle between "Teacher Routine" and "Student Routine" (button group)
- Search form (different for teacher vs. student mode)
- Result summary card with faculty/section info
- No results message if search returns nothing
- Weekly accordion with tables (similar to My Routine)

**Bootstrap Components:**
- Buttons for mode toggle (`.btn-primary`, `.btn-outline-primary`)
- Input group (`.input-group`, `.input-group-lg`, `.input-group-text`)
- Select dropdowns, cards, accordion, tables
- `.routine-type-switch` custom class (lines 44-70)

**Top 3 Usability Problems (375px phone):**
1. **Mode toggle buttons wrap on very narrow screens**: Two buttons side-by-side may not fit comfortably
2. **Student search form has 4 fields**: Department, Batch, Section, Search button — stacks into tall form
3. **Teacher search input with icon wraps**: Line 85-98 input group may have spacing issues when keyboard appears

---

### 3.9 Admin Dashboard
**File:** `app/templates/dashboard/dashboard.html`

**What User Sees:**
- Administrator badge and welcome message
- "Upload Routine" button in header
- 5 stat cards showing counts (Users, Departments, Teachers, Classrooms, Active Semester)
- "Management Modules" section heading
- 6 large action cards for different admin functions

**Bootstrap Components:**
- Cards (`.card`, `.border-0`, `.shadow-sm`)
- Grid (`.col-md-6`, `.col-xl-3`, `.col-xl-4`)
- Badges, buttons, icons
- Flexbox utilities (`.d-flex`, `.justify-content-between`)

**Top 3 Usability Problems (375px phone):**
1. **Stat cards become very long column**: 5 cards stacked means lots of scrolling before reaching action cards
2. **Management cards duplicate information**: Both stat cards and management cards show similar info (e.g., "Classrooms" appears twice)
3. **No quick access to most urgent task**: Admin likely wants to go to "Routine Imports" or "Users" most frequently, but these are buried among 6 equal-priority cards

---

## 4. Missing States

### Empty Results
**IMPLEMENTED:**
- Student My Routine: "No class found" message (lines 100-107 in `student/dashboard.html`)
- My Routine: "No classes scheduled for [day]" (lines 284-287 in `student/my_routine.html`)
- Teacher My Routine: "No published class found" (line 128 in `teacher/dashboard.html`)
- Routine Search: "No results found" (lines 197-234 in `main/routine_search.html`)
- Classroom Finder: Conditional rendering (only shows results if they exist)

**MISSING:**
- Public routine search: no illustration or helpful next steps when no semester is active (just alert on line 36-38)

### Loading States
**MISSING EVERYWHERE:**
- No loading spinners, skeleton screens, or "Searching..." indicators
- Form submissions have no visual feedback during processing
- Tables and accordions appear instantly or not at all (no progressive loading)

**Recommendation:** Add loading states for:
- Form submissions (disable button, show spinner)
- Search operations (especially classroom finder)
- Large table rendering

### Form Errors
**IMPLEMENTED:**
- Login page: Error loops for email and password fields (lines 42-46, 59-63 in `auth/login.html`)

**MISSING:**
- Register page: **No error rendering blocks for any form field** despite having 7+ inputs
- Classroom finder: No validation error display (form uses HTML5 `required` but no custom error styling)
- Profile update form: No visible error rendering

**Recommendation:** Add consistent error display pattern to all forms:
```jinja
{% for error in form.field_name.errors %}
<div class="text-danger small mt-1">{{ error }}</div>
{% endfor %}
```

### Flash Messages
**IMPLEMENTED:**
- Global flash message rendering in `base.html` (lines 553-574)
- Uses Bootstrap alerts with dismiss button
- Supports categories (maps to Bootstrap alert types)

**ISSUES:**
1. **No icons in flash messages**: Just text and dismiss button
2. **Position not fixed**: Messages scroll with page content
3. **No animation**: Alerts appear instantly without fade-in
4. **No auto-dismiss**: User must manually close every message

---

## 5. Accessibility Problems

### Missing or Improper Labels

**GOOD:**
- All form inputs in login, register, profile use `{{ form.field.label() }}` pattern
- Classroom finder form has proper `<label for="...">` elements

**PROBLEMATIC:**
- Register page: Student academic fields container (line 70-117) has `<h5>` heading but no `<fieldset>` or `role="group"`
- Accordion buttons: Use `aria-expanded` and `aria-controls` correctly (good)
- Tables: No `<caption>` elements on any data tables
- Search input on routine_search: Input group icon (line 86-88) is decorative but not hidden with `aria-hidden="true"`

### Contrast Issues

**POTENTIALLY INSUFFICIENT:**
- `.text-muted` color `#6b7280` on white may fail WCAG AA for small text
- `.eyebrow` class uses `#0d6efd` (primary blue) on `var(--app-bg)` `#f5f7fb` — needs manual testing
- Badge text colors: `.badge.text-bg-light` with border uses light gray text that may not have sufficient contrast
- Table header background `.table-light` with default text

**UNKNOWN:** Cannot verify without contrast checker, but these should be tested.

### Alt Text
**MISSING:**
- No images found in audited templates (only icon fonts used)
- Icon fonts (Bootstrap Icons via `<i class="bi bi-...">`) have no `aria-label` or `sr-only` text
- Decorative icons should have `aria-hidden="true"`
- Meaningful icons (e.g., search icon in input group) should have accessible labels

### Focus Styles
**MISSING CUSTOM FOCUS STYLES:**
- No custom `:focus` or `:focus-visible` styles defined in the CSS block
- Relies entirely on Bootstrap's default focus styles
- Navbar links (lines 69-81) have hover and active styles but no explicit focus style

**RECOMMENDATION:** Add visible focus indicators:
```css
.nav-link:focus-visible {
    outline: 2px solid #0d6efd;
    outline-offset: 2px;
}
```

### Table Markup
**PROBLEMATIC:**
- **No `<caption>` elements**: All tables (routine tables, classroom finder results, teacher schedules) lack captions
- **Headers correct**: All use `<thead>` and `<th>` appropriately
- **Missing scope attributes**: `<th>` elements don't explicitly set `scope="col"`

**EXAMPLE FIX:**
```html
<table class="table table-hover align-middle mb-0">
    <caption class="visually-hidden">Weekly class schedule</caption>
    <thead class="table-light">
        <tr>
            <th scope="col">Status</th>
            <th scope="col">Time</th>
            <!-- ... -->
        </tr>
    </thead>
    <!-- ... -->
</table>
```

### Keyboard Navigation
**ISSUES:**
- Dropdown menus rely on Bootstrap JS (should work but not verified)
- Accordion components use Bootstrap's collapse (should work)
- Custom JavaScript in register.html (lines 162-196) for toggling student fields — does not manage focus
- "Use Now" button in classroom_finder.html (line 557) uses `addEventListener` but no keyboard handling verified

### Semantic HTML
**GOOD:**
- Proper heading hierarchy (h1, h2, h3, h4)
- Use of `<main>`, `<nav>`, `<footer>` landmarks
- Forms use `<form>` elements

**MISSING:**
- No `<section>` elements with `aria-labelledby` for major page regions
- No skip link ("Skip to main content") in navbar

---

## 6. Duplicated HTML → Reusable Macros/Includes

### Severe Duplication

#### 6.1 Weekly Routine Accordion
**Appears in:**
- `student/my_routine.html` (lines 137-297)
- `teacher/my_routine.html` (lines 137-280)
- `main/routine_search.html` (lines 273-448)

**Differences:**
- Column headers vary (student shows Faculty, teacher shows Students)
- Status badge logic slightly different
- Some tables have 6 columns, others have 5 or different order

**Recommendation:**
Create `macros/routine_accordion.html`:
```jinja
{% macro weekly_routine_accordion(groups, mode='student') %}
<!-- Accordion with configurable columns based on mode -->
{% endmacro %}
```

#### 6.2 Next Class Card
**Appears in:**
- `student/dashboard.html` (lines 50-120)
- `student/my_routine.html` (lines 108-147)
- `teacher/dashboard.html` (lines 81-139)
- `teacher/my_routine.html` (lines 103-126)

**Structure:**
- Card with "Next Class" heading
- Course name, day, time, room
- Status badge (Ongoing/Starts in X/Future date)
- Button to view full routine

**Recommendation:**
Create `macros/next_class_card.html`:
```jinja
{% macro next_class_card(next_class, route_name) %}
<!-- Reusable next class display -->
{% endmacro %}
```

#### 6.3 Page Header with Semester Badge
**Appears in:**
- `student/dashboard.html` (lines 9-27)
- `student/my_routine.html` (lines 9-28)
- `student/classroom_finder.html` (lines 9-25)
- `teacher/dashboard.html` (lines 9-32)
- `teacher/my_routine.html` (lines 9-28)
- `main/routine_search.html` (lines 9-33)

**Structure:**
- Flexbox container with title/description on left
- Semester badge on right
- Sometimes includes eyebrow label or role badge

**Recommendation:**
Create `macros/page_header.html`:
```jinja
{% macro page_header(title, description, semester=None, eyebrow=None, badge=None) %}
<!-- Consistent page header -->
{% endmacro %}
```

#### 6.4 Stat Cards
**Appears in:**
- `student/my_routine.html` (lines 54-104) — Department, Batch, Weekly Classes
- `teacher/my_routine.html` (lines 49-99) — Faculty, Department, Weekly Classes
- `admin/dashboard.html` (lines 24-84) — Users, Departments, Teachers, Classrooms, Active Semester

**Structure:**
- Card with label (muted text) and value (bold)
- Sometimes includes icon

**Recommendation:**
Create `macros/stat_card.html`:
```jinja
{% macro stat_card(label, value, icon=None) %}
<!-- Reusable stat display card -->
{% endmacro %}
```

#### 6.5 Feature/Action Cards
**Appears in:**
- `main/home.html` (lines 110-179) — 4 feature cards
- `student/dashboard.html` (lines 122-195) — 3 action cards
- `teacher/dashboard.html` (lines 219-267) — 2 action cards
- `admin/dashboard.html` (lines 89-209) — 6 management module cards

**Structure:**
- Card with icon, heading, description, button/link
- Icon at top, text in middle, button at bottom

**Recommendation:**
Create `macros/action_card.html`:
```jinja
{% macro action_card(icon, title, description, button_text, button_url, button_class='btn-primary') %}
<!-- Reusable action card -->
{% endmacro %}
```

#### 6.6 Table Headers for Class Schedules
**Appears in:**
- Multiple routine tables with variations of: Status, Time, Course, Faculty, Room, Students, Type

**Recommendation:**
Create `macros/class_table.html`:
```jinja
{% macro class_schedule_table(results, columns=['status', 'time', 'course', 'faculty', 'room', 'type']) %}
<!-- Configurable class schedule table -->
{% endmacro %}
```

#### 6.7 Empty State Messages
**Appears in:**
- Multiple "No classes found" messages
- "No results" messages

**Recommendation:**
Create `macros/empty_state.html`:
```jinja
{% macro empty_state(message, icon=None, action_text=None, action_url=None) %}
<!-- Consistent empty state display -->
{% endmacro %}
```

### Moderate Duplication

#### 6.8 Form Field Rendering with Errors
**Pattern repeats in:**
- `auth/login.html` (lines 32-64)
- `auth/register.html` (fields without error rendering)
- `auth/profile.html` (lines 175-205)

**Recommendation:**
Use Flask-WTF's field rendering or create macro:
```jinja
{% macro render_field(field, placeholder='') %}
{{ field.label(class="form-label fw-semibold") }}
{{ field(class="form-control", placeholder=placeholder) }}
{% for error in field.errors %}
<div class="text-danger small mt-1">{{ error }}</div>
{% endfor %}
{% endmacro %}
```

#### 6.9 Alert/Warning Banners
**Appears in:**
- Profile incomplete warnings (student pages)
- Faculty not linked warnings (teacher pages)
- No semester warnings

**Recommendation:**
Create `macros/alert.html`:
```jinja
{% macro alert(type, heading, message, action_text=None, action_url=None) %}
<!-- Reusable alert component -->
{% endmacro %}
```

### Minor Duplication

#### 6.10 Error Pages
**Files:** `errors/403.html`, `errors/404.html`, `errors/500.html`

**Structure:** Nearly identical with different:
- Icon and color
- Error code
- Heading and message
- Button actions

**Recommendation:**
Create `errors/error_base.html` with parameters or single error template that accepts error code, message, etc.

---

## Summary

### CSS Architecture
- **All CSS in one `<style>` block** (412 lines in `base.html`)
- **No external stylesheets**
- **Minimal use of design tokens** (only 5 CSS custom properties defined)
- **Extensive hardcoding** of colors, spacing, fonts, shadows

### Component Library
- **Bootstrap 5.3.3** from CDN
- **Bootstrap Icons 1.11.3** from CDN
- **No custom JavaScript files** (inline scripts only)

### Consistency
- **Visual consistency is good**: Design language is cohesive across pages
- **Code consistency is poor**: Massive duplication of HTML patterns

### Mobile Experience
- **Responsive but not optimized**: All pages work on mobile but suffer from:
  - Horizontal table scrolling
  - Tall stacked cards requiring excessive scrolling
  - Form fields that consume too much vertical space

### Accessibility Compliance
- **WCAG Level:** Likely fails AA on multiple criteria
- **Critical issues:** Missing table captions, no focus styles, missing alt/aria labels, potential contrast failures
- **Positive:** Semantic HTML, proper heading hierarchy, keyboard-accessible components (via Bootstrap)

### Recommendations Priority

**HIGH:**
1. Extract duplicated weekly routine accordion into reusable macro
2. Add form error rendering to register page
3. Add loading states to search forms
4. Add `<caption>` elements to all tables
5. Extract all CSS to external stylesheet(s)

**MEDIUM:**
6. Create design token system for colors, spacing, typography
7. Extract next class card, page header, stat cards into macros
8. Add custom focus styles
9. Add `aria-label` to icon elements
10. Reduce mobile table columns or use card layout instead

**LOW:**
11. Add auto-dismiss to flash messages
12. Consolidate error page templates
13. Add illustrations to empty states
14. Add progress indicators to multi-step forms

---

**End of UI Audit Report**
