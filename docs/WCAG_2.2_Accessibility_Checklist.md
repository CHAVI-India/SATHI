# WCAG 2.2 Accessibility Checklist

## 1. Perceivable

*Web content must be available to the senses -- sight, hearing and/or
touch.*

  -------------------------------------------------------------------------------
  Guideline           Success Criterion Level             Requirements /
                                                          Assessment Checklist
  ------------------- ----------------- ----------------- -----------------------
  **1.1 Text          1.1.1 Non-text    A                 Images, image buttons
  Alternatives**      Content                             and image map hotspots
                                                          have appropriate
                                                          alternative text.
                                                          Decorative images use
                                                          empty alt text. Complex
                                                          images have equivalent
                                                          descriptions. Form
                                                          buttons and inputs have
                                                          descriptive accessible
                                                          names. Multimedia and
                                                          frames have appropriate
                                                          text identification and
                                                          titles.

  **1.2 Time-based    1.2.1 Audio-only  A                 Descriptive transcripts
  Media**             and Video-only                      are provided for
                      (Prerecorded)                       prerecorded audio-only
                                                          content. Video-only
                                                          content has a
                                                          descriptive transcript
                                                          or audio description.

                      1.2.2 Captions    A                 Synchronized captions
                      (Prerecorded)                       are provided for
                                                          prerecorded video
                                                          content.

                      1.2.3 Audio       A                 A descriptive
                      Description or                      transcript or audio
                      Media Alternative                   description is provided
                      (Prerecorded)                       for prerecorded video
                                                          when relevant visual
                                                          information is not
                                                          conveyed through audio.

                      1.2.4 Captions    AA                Synchronized captions
                      (Live)                              are provided for live
                                                          media containing audio.

                      1.2.5 Audio       AA                Audio descriptions are
                      Description                         provided for
                      (Prerecorded)                       prerecorded video when
                                                          relevant visual content
                                                          is not conveyed through
                                                          audio.

                      1.2.6 Sign        AAA               Sign language video is
                      Language                            provided for media
                      (Prerecorded)                       containing audio.

                      1.2.7 Extended    AAA               An alternative video
                      Audio Description                   version with pauses is
                      (Prerecorded)                       provided when audio
                                                          descriptions cannot
                                                          otherwise be
                                                          incorporated.

                      1.2.8 Media       AAA               A descriptive
                      Alternative                         transcript is provided
                      (Prerecorded)                       for prerecorded video
                                                          content.

                      1.2.9 Audio-only  AAA               A descriptive text
                      (Live)                              transcript is provided
                                                          for live audio content.

  **1.3 Adaptable**   1.3.1 Info and    A                 Semantic markup
                      Relationships                       identifies headings,
                                                          regions, lists and
                                                          special text. Tables
                                                          use appropriate headers
                                                          and cell associations.
                                                          Form inputs have
                                                          associated labels and
                                                          related controls are
                                                          grouped appropriately.

                      1.3.2 Meaningful  A                 Reading and navigation
                      Sequence                            order is logical and
                                                          intuitive.

                      1.3.3 Sensory     A                 Instructions do not
                      Characteristics                     rely solely on shape,
                                                          size, visual location
                                                          or sound.

                      1.3.4 Orientation AA                Content is not
                                                          restricted to portrait
                                                          or landscape
                                                          orientation unless
                                                          essential.

                      1.3.5 Identify    AA                Input fields collecting
                      Input Purpose                       specified personal
                                                          information have
                                                          appropriate
                                                          autocomplete
                                                          attributes.

                      1.3.6 Identify    AAA               Regions and landmarks
                      Purpose                             identify page sections.
                                                          ARIA is used
                                                          appropriately to
                                                          identify interface
                                                          component purposes.

  **1.4               1.4.1 Use of      A                 Color is not the sole
  Distinguishable**   Color                               means of conveying
                                                          information or
                                                          distinguishing
                                                          elements. Links are
                                                          distinguishable from
                                                          surrounding text.

                      1.4.2 Audio       A                 Automatically playing
                      Control                             audio lasting more than
                                                          three seconds can be
                                                          paused, stopped, muted
                                                          or have its volume
                                                          adjusted.

                      1.4.3 Contrast    AA                Normal text has a
                      (Minimum)                           contrast ratio of at
                                                          least 4.5:1. Large text
                                                          has a contrast ratio of
                                                          at least 3:1.

                      1.4.4 Resize Text AA                Content remains
                                                          readable and functional
                                                          when text is resized to
                                                          200%.

                      1.4.5 Images of   AA                Text is used instead of
                      Text                                images of text when the
                                                          same presentation can
                                                          be achieved using text.

                      1.4.6 Contrast    AAA               Normal text has a
                      (Enhanced)                          contrast ratio of at
                                                          least 7:1. Large text
                                                          has a contrast ratio of
                                                          at least 4.5:1.

                      1.4.7 Low or No   AAA               Audio containing speech
                      Background Audio                    has no or very low
                                                          background noise.

                      1.4.8 Visual      AAA               Text blocks have
                      Presentation                        appropriate line
                                                          length, spacing,
                                                          alignment and
                                                          foreground/background
                                                          colours. Text does not
                                                          require horizontal
                                                          scrolling when resized.

                      1.4.9 Images of   AAA               Images of text are used
                      Text (No                            only for decoration or
                      Exception)                          where the information
                                                          cannot be presented
                                                          using text alone.

                      1.4.10 Reflow     AA                Content remains
                                                          functional without loss
                                                          of information or
                                                          horizontal scrolling at
                                                          a width of 320 CSS
                                                          pixels, except for
                                                          content requiring
                                                          two-dimensional layout.

                      1.4.11 Non-text   AA                Graphical objects and
                      Contrast                            user interface
                                                          components have a
                                                          contrast ratio of at
                                                          least 3:1 against
                                                          adjacent colours.

                      1.4.12 Text       AA                No loss of content or
                      Spacing                             functionality occurs
                                                          when users adjust
                                                          paragraph, line, word
                                                          and letter spacing to
                                                          the specified WCAG
                                                          values.

                      1.4.13 Content on AA                Additional content
                      Hover or Focus                      displayed on hover or
                                                          keyboard focus can be
                                                          dismissed, remains
                                                          accessible when the
                                                          pointer moves to it,
                                                          and stays visible until
                                                          appropriately
                                                          dismissed.
  -------------------------------------------------------------------------------

## 2. Operable

*Interface forms, controls and navigation must be operable.*

  --------------------------------------------------------------------------
  Guideline         Success Criterion   Level             Requirements /
                                                          Assessment
                                                          Checklist
  ----------------- ------------------- ----------------- ------------------
  **2.1 Keyboard    2.1.1 Keyboard      A                 All functionality
  Accessible**                                            is available
                                                          through a
                                                          keyboard, except
                                                          where the
                                                          underlying
                                                          function
                                                          inherently
                                                          requires a
                                                          different input.
                                                          Keyboard shortcuts
                                                          do not conflict
                                                          with assistive
                                                          technology
                                                          shortcuts.

                    2.1.2 No Keyboard   A                 Keyboard focus can
                    Trap                                  move to and from
                                                          all navigable
                                                          elements without
                                                          becoming trapped.

                    2.1.3 Keyboard (No  AAA               All functionality
                    Exception)                            is available
                                                          through a
                                                          keyboard.

                    2.1.4 Character Key A                 Single-character
                    Shortcuts                             keyboard shortcuts
                                                          can be disabled,
                                                          remapped or
                                                          restricted to
                                                          activation when
                                                          the relevant
                                                          component has
                                                          focus.

  **2.2 Enough      2.2.1 Timing        A                 Users can turn
  Time**            Adjustable                            off, adjust or
                                                          extend time
                                                          limits, subject to
                                                          specified
                                                          exceptions.

                    2.2.2 Pause, Stop,  A                 Automatically
                    Hide                                  moving, blinking,
                                                          scrolling or
                                                          updating content
                                                          can be paused,
                                                          stopped or hidden
                                                          where required.

                    2.2.3 No Timing     AAA               Content and
                                                          functionality have
                                                          no time limits or
                                                          constraints.

                    2.2.4 Interruptions AAA               Users can postpone
                                                          or suppress
                                                          interruptions such
                                                          as alerts and page
                                                          updates.

                    2.2.5               AAA               Users can
                    Re-authenticating                     re-authenticate
                                                          after session
                                                          expiry without
                                                          losing their
                                                          current work.

                    2.2.6 Timeouts      AAA               Users are warned
                                                          about timeouts
                                                          that could result
                                                          in data loss,
                                                          unless the data is
                                                          preserved for
                                                          longer than 20
                                                          hours of
                                                          inactivity.

  **2.3 Seizures    2.3.1 Three Flashes A                 Content does not
  and Physical      or Below Threshold                    flash more than
  Reactions**                                             three times per
                                                          second unless it
                                                          meets the
                                                          specified flash
                                                          threshold
                                                          conditions.

                    2.3.2 Three Flashes AAA               No page content
                                                          flashes more than
                                                          three times per
                                                          second.

                    2.3.3 Animation     AAA               Users can disable
                    from Interactions                     non-essential
                                                          animation and
                                                          movement triggered
                                                          by interactions.

  **2.4 Navigable** 2.4.1 Bypass Blocks A                 A mechanism is
                                                          available to
                                                          bypass repeated
                                                          navigation blocks,
                                                          such as a skip
                                                          navigation link.

                    2.4.2 Page Titled   A                 Each web page has
                                                          a descriptive and
                                                          informative title.

                    2.4.3 Focus Order   A                 Navigation order
                                                          of links, controls
                                                          and other
                                                          interactive
                                                          elements is
                                                          logical and
                                                          intuitive.

                    2.4.4 Link Purpose  A                 Link purpose can
                    (In Context)                          be determined from
                                                          the link text or
                                                          its context. Links
                                                          leading to
                                                          different
                                                          destinations are
                                                          distinguishable.

                    2.4.5 Multiple Ways AA                At least two
                                                          methods are
                                                          available to
                                                          locate pages, such
                                                          as search,
                                                          sitemap, related
                                                          links or table of
                                                          contents.

                    2.4.6 Headings and  AA                Headings and form
                    Labels                                labels are
                                                          descriptive and
                                                          informative.

                    2.4.7 Focus Visible AA                Keyboard focus is
                                                          visibly indicated
                                                          on interactive
                                                          elements.

                    2.4.8 Location      AAA               The user's
                                                          location within a
                                                          sequence or
                                                          complex website
                                                          structure is
                                                          indicated.

                    2.4.9 Link Purpose  AAA               The purpose of
                    (Link Only)                           each link can be
                                                          determined from
                                                          its text alone.

                    2.4.10 Section      AAA               Individual
                    Headings                              sections are
                                                          identified using
                                                          appropriate
                                                          headings.

                    2.4.11 Focus Not    AA                Keyboard-focused
                    Obscured (Minimum)                    elements are not
                                                          entirely hidden by
                                                          other content.

                    2.4.12 Focus Not    AAA               Keyboard-focused
                    Obscured (Enhanced)                   elements remain
                                                          entirely visible.

                    2.4.13 Focus        AAA               Custom focus
                    Appearance                            indicators meet
                                                          minimum contrast
                                                          and area
                                                          requirements.

  **2.5 Input       2.5.1 Pointer       A                 Multipoint or
  Modalities**      Gestures                              path-based
                                                          gestures have
                                                          equivalent
                                                          single-pointer
                                                          alternatives
                                                          unless essential.

                    2.5.2 Pointer       A                 Pointer actions
                    Cancellation                          avoid unintended
                                                          activation and
                                                          provide mechanisms
                                                          to cancel or
                                                          reverse actions
                                                          where appropriate.

                    2.5.3 Label in Name A                 Accessible names
                                                          of interface
                                                          components include
                                                          their visible text
                                                          labels.

                    2.5.4 Motion        A                 Motion-triggered
                    Actuation                             functionality can
                                                          be disabled and
                                                          has an equivalent
                                                          standard control.

                    2.5.5 Target Size   AAA               Clickable targets
                                                          are at least 44 ×
                                                          44 CSS pixels,
                                                          subject to
                                                          specified
                                                          exceptions.

                    2.5.6 Concurrent    AAA               Content does not
                    Input Mechanisms                      restrict users to
                                                          a single input
                                                          mechanism.

                    2.5.7 Dragging      AA                Dragging
                    Movements                             functionality has
                                                          an equivalent
                                                          single-pointer
                                                          alternative unless
                                                          dragging is
                                                          essential.

                    2.5.8 Target Size   AA                Pointer targets
                    (Minimum)                             are at least 24 ×
                                                          24 CSS pixels,
                                                          subject to
                                                          specified
                                                          exceptions.
  --------------------------------------------------------------------------

## 3. Understandable

*Information and operation of the user interface must be
understandable.*

  -----------------------------------------------------------------------
  Guideline         Success Criterion Level             Requirements /
                                                        Assessment
                                                        Checklist
  ----------------- ----------------- ----------------- -----------------
  **3.1 Readable**  3.1.1 Language of A                 The default
                    Page                                language of each
                                                        web page is
                                                        identified using
                                                        the appropriate
                                                        language
                                                        attribute.

                    3.1.2 Language of AA                Changes in
                    Parts                               language within
                                                        page content are
                                                        appropriately
                                                        identified.

                    3.1.3 Unusual     AAA               Unusual,
                    Words                               ambiguous or
                                                        specialised words
                                                        are explained
                                                        through
                                                        definitions,
                                                        glossaries or
                                                        contextual
                                                        descriptions.

                    3.1.4             AAA               Unfamiliar
                    Abbreviations                       abbreviations are
                                                        expanded or
                                                        explained.

                    3.1.5 Reading     AAA               Simplified
                    Level                               alternatives are
                                                        provided for
                                                        content that
                                                        exceeds the
                                                        reading level of
                                                        approximately
                                                        nine years of
                                                        primary
                                                        education.

                    3.1.6             AAA               Pronunciation
                    Pronunciation                       guidance is
                                                        provided when
                                                        necessary to
                                                        understand the
                                                        meaning of words.

  **3.2             3.2.1 On Focus    A                 Receiving focus
  Predictable**                                         does not
                                                        unexpectedly
                                                        change the
                                                        context or
                                                        behaviour of the
                                                        page.

                    3.2.2 On Input    A                 Changing a
                                                        control or
                                                        entering
                                                        information does
                                                        not unexpectedly
                                                        change the
                                                        context unless
                                                        users are
                                                        informed
                                                        beforehand.

                    3.2.3 Consistent  AA                Repeated
                    Navigation                          navigation
                                                        mechanisms appear
                                                        in the same
                                                        relative order
                                                        across pages.

                    3.2.4 Consistent  AA                Components with
                    Identification                      the same
                                                        functionality are
                                                        identified
                                                        consistently
                                                        throughout the
                                                        website.

                    3.2.5 Change on   AAA               Significant
                    Request                             changes in
                                                        context are
                                                        initiated by
                                                        users or can be
                                                        disabled.

                    3.2.6 Consistent  A                 Contact and
                    Help                                self-help
                                                        mechanisms are
                                                        presented
                                                        consistently
                                                        across pages
                                                        where provided.

  **3.3 Input       3.3.1 Error       A                 Input errors are
  Assistance**      Identification                      clearly
                                                        identified, with
                                                        accessible
                                                        descriptions and
                                                        guidance to the
                                                        problematic
                                                        field.

                    3.3.2 Labels or   A                 Input fields have
                    Instructions                        appropriate
                                                        labels or
                                                        instructions
                                                        describing the
                                                        required
                                                        information.

                    3.3.3 Error       AA                Suggestions are
                    Suggestion                          provided to help
                                                        users correct
                                                        detected input
                                                        errors.

                    3.3.4 Error       AA                Legal, financial
                    Prevention                          and data
                    (Legal,                             submissions or
                    Financial, Data)                    changes can be
                                                        reversed,
                                                        verified or
                                                        confirmed.

                    3.3.5 Help        AAA               Contextual
                                                        instructions and
                                                        assistance are
                                                        provided to
                                                        support users
                                                        completing forms.

                    3.3.6 Error       AAA               User submissions
                    Prevention (All)                    can be reversed,
                                                        verified or
                                                        confirmed.

                    3.3.7 Redundant   A                 Information
                    Entry                               already entered
                                                        during a
                                                        single-session
                                                        process is
                                                        automatically
                                                        populated or
                                                        available for
                                                        selection,
                                                        subject to
                                                        specified
                                                        exceptions.

                    3.3.8 Accessible  AA                Authentication
                    Authentication                      does not require
                    (Minimum)                           cognitive
                                                        function tests
                                                        unless an
                                                        accessible
                                                        alternative or
                                                        specified
                                                        exception is
                                                        available.

                    3.3.9 Accessible  AAA               Authentication
                    Authentication                      does not require
                    (Enhanced)                          cognitive
                                                        function tests
                                                        unless an
                                                        accessible
                                                        alternative is
                                                        available.
  -----------------------------------------------------------------------

## 4. Robust

*Content must be compatible with a wide variety of user agents,
including assistive technologies.*

  ------------------------------------------------------------------------
  Guideline         Success Criterion Level             Requirements /
                                                        Assessment
                                                        Checklist
  ----------------- ----------------- ----------------- ------------------
  **4.1             4.1.1 Parsing     Obsolete /        This criterion was
  Compatible**                        Removed           removed from WCAG
                                                        2.2 in 2023 and is
                                                        no longer
                                                        applicable.

                    4.1.2 Name, Role, A                 Markup follows
                    Value                               HTML
                                                        specifications.
                                                        Forms, input
                                                        labels and frame
                                                        titles are
                                                        appropriately
                                                        implemented. ARIA
                                                        is used where
                                                        necessary to
                                                        communicate
                                                        component names,
                                                        roles and values.

                    4.1.3 Status      AA                Important status
                    Messages                            messages are
                                                        programmatically
                                                        identifiable and
                                                        can be
                                                        communicated to
                                                        assistive
                                                        technologies
                                                        without requiring
                                                        focus to move to
                                                        the message.
  ------------------------------------------------------------------------

------------------------------------------------------------------------

## Suggested Audit Columns

For an actual website accessibility audit, the following additional
columns can be added to each table:

-   Compliance status (Compliant / Partially Compliant / Non-compliant /
    Not Applicable)
-   Evidence / observations
-   Identified issues
-   Corrective actions
