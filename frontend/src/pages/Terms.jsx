import { useNavigate } from "react-router-dom";
import ThemeToggle from "../components/ThemeToggle";
import styles from "./Terms.module.css";

// "last modified" values live in the <time> tags below.
export default function Terms() {
  const navigate = useNavigate();

  function goBack() {
    // opened in a new tab or pasted URL: there is nothing to go back to
    if (window.history.state && window.history.state.idx > 0) {
      navigate(-1);
    } else {
      navigate("/");
    }
  }

  return (
    <div className={styles.page}>
      <div className={styles.themeCorner}>
        <ThemeToggle />
      </div>
      <main className={styles.card}>
        <button type="button" className={styles.back} onClick={goBack}>
          Back
        </button>
        <h1 className={styles.title}>Terms of Service and Privacy Policy</h1>
        <nav aria-label="Legal documents" className={styles.toc}>
          <a href="#terms-of-service">Terms of Service</a>
          <a href="#privacy-policy">Privacy Policy</a>
        </nav>

        <section id="terms-of-service" aria-labelledby="tos-title">
          <h2 id="tos-title">Terms of Service</h2>
          <p className={styles.meta}>
            Last modified:{" "}
            <time dateTime="2026-12-09T13:03:00-06:00">
              December 9, 2026, 1:03 PM CST
            </time>
          </p>

          <h3>1. Agreement to Terms</h3>
          <p>
            These Terms of Service (the "Terms") are a binding agreement between
            you and Smart Campus Assistant ("SCA," "we," "us," or "our"), the
            operator of the website at sca-app.me and its related services (the
            "Service"). By creating an account, checking the box to agree to
            these Terms, or accessing or using the Service, you acknowledge that
            you have read and understood these Terms and the Privacy Policy
            below (which is incorporated into these Terms by reference), and
            that you agree to be bound by both. If you do not agree, you must
            not create an account or use the Service.
          </p>
          <p>
            SCA is an independent project. It is not affiliated with, endorsed
            by, or sponsored by any college, university, or other educational
            institution, or by RateMyProfessors.
          </p>

          <h3>2. Definitions</h3>
          <ul>
            <li>
              "Institution" means a postsecondary educational institution
              located in the United States.
            </li>
            <li>
              "Institution Personnel" means any person who is employed or
              engaged by an Institution as an instructor, professor, lecturer,
              adjunct, or other faculty member, or as a staff member,
              administrator, or contractor.
            </li>
            <li>
              "User Content" means reviews, ratings, comments, replies, votes,
              messages, appointment requests, profile information, and any other
              material you submit to or through the Service.
            </li>
          </ul>

          <h3>3. Eligibility and Certifications</h3>
          <p>
            3.1 Student status. You represent, warrant, and certify that, when
            you register and every time you use the Service, you are currently
            enrolled as a student at a four-year university or two-year college
            located in the United States that is accredited by an accrediting
            agency recognized by the U.S. Department of Education.
          </p>
          <p>
            3.2 Not Institution Personnel. You represent, warrant, and certify
            that you are not, and will not become while you hold an account,
            Institution Personnel of any Institution in the United States.
          </p>
          <p>
            3.3 No assistance to Institution Personnel. You will not use the
            Service to aid or assist any Institution Personnel in any fashion,
            directly or indirectly. This includes, without limitation: sharing,
            forwarding, copying, or disclosing content available on the Service
            (such as reviews) to Institution Personnel; replying to, upvoting,
            downvoting, or otherwise interacting with posts, reviews, or
            comments at the request, direction, or for the benefit of
            Institution Personnel; and posting reviews or other content on the
            Service at the request, direction, or for the benefit of Institution
            Personnel.
          </p>
          <p>
            3.4 Age. You must be at least 14 years old to use the Service. If
            you are under the age of majority in your state of residence, you
            represent that a parent or legal guardian has permitted you to agree
            to these Terms.
          </p>
          <p>
            3.5 Verification. We may require you to verify your student status
            by email one-time code, single sign-on, document review, or other
            methods we choose. We may limit, deny, or revoke access to any
            feature if verification is not completed or if we reasonably doubt
            the information you provided.
          </p>
          <p>
            3.6 Misrepresentation. Any inaccurate certification in this Section
            3 is a material breach of these Terms. We may immediately suspend or
            terminate your account, remove your User Content, and pursue any
            remedy available to us under law.
          </p>

          <h3>4. Accounts and Security</h3>
          <p>
            You are responsible for keeping your credentials confidential and
            for all activity under your account. You may maintain only one
            account, and you may not sell, transfer, or share your account.
            Notify us promptly at the contact address below if you suspect
            unauthorized access.
          </p>

          <h3>5. Acceptable Use</h3>
          <p>
            5.1 You certify that you do not intend to, and will not, do any of
            the following:
          </p>
          <ul>
            <li>
              Malicious activity: introduce malware; probe, scan, or test the
              vulnerability of the Service; breach or circumvent security or
              authentication measures; use bots, scrapers, or other automated
              means to access or extract data; or interfere with or disrupt the
              Service or its infrastructure.
            </li>
            <li>
              Harassment: harass, threaten, intimidate, abuse, defame, or
              impersonate any person, or publish another person's private or
              personally identifying information.
            </li>
            <li>
              Spam: submit unsolicited, repetitive, deceptive, or commercial
              content, or flood the Service with content, requests, messages, or
              votes.
            </li>
            <li>
              Evasion: attempt to evade or circumvent any restriction on your
              account or on the Service, including rate limits, CAPTCHAs,
              verification requirements, suspensions, bans, or geographic
              restrictions, or create a new account after one has been suspended
              or terminated.
            </li>
            <li>
              Misleading administrators: provide false, altered, or misleading
              information or documents to SCA administrators or support.
            </li>
            <li>
              Falsified content: falsify any content you share, including
              reviews, ratings, comments, votes, and profile information, or
              manipulate ratings or votes individually or in coordination with
              others.
            </li>
            <li>
              Violate any applicable law or the rights of any third party.
            </li>
          </ul>
          <p>
            5.2 We may investigate suspected violations and take any action we
            consider appropriate, including removing content, restricting
            features, and suspending or terminating accounts, with or without
            notice.
          </p>

          <h3>6. User Content</h3>
          <p>
            6.1 You retain ownership of your User Content. 6.2 You grant SCA a
            non-exclusive, worldwide, royalty-free, sublicensable license to
            host, store, reproduce, format, display, and distribute your User
            Content within the Service and as needed to operate, secure, and
            improve the Service. 6.3 Reviews and ratings must reflect your own
            honest experience and opinion. You are solely responsible for your
            User Content, and you represent that you have the right to submit it
            and that it does not infringe or violate the rights of any third
            party. 6.4 We may monitor, edit, remove, or refuse User Content at
            our discretion, but we have no obligation to do so. User Content
            expresses the views of its author and not of SCA, and we do not
            endorse or verify it.
          </p>

          <h3>7. Accuracy of Information You Provide</h3>
          <p>
            You agree that all information and data you provide to or on the
            Service is accurate, complete, and up to date to the best of your
            knowledge, and you agree to promptly update it if it changes. We may
            deny verification, restrict features, or suspend or terminate
            accounts based on inaccurate or incomplete information.
          </p>

          <h3>8. Third-Party Services and Content</h3>
          <p>
            The Service displays or relies on content and services from third
            parties, including RateMyProfessors, College Scorecard, and
            institutional websites. We do not control, endorse, or guarantee the
            accuracy, completeness, or availability of third-party content, and
            your use of any third-party service is subject to that third party's
            own terms and policies.
          </p>

          <h3>9. Informational and AI-Generated Content</h3>
          <p>
            Campus information, chatbot responses, recommendations, and
            machine-learning classifications on the Service are provided for
            general informational purposes only. They may be incomplete,
            outdated, or inaccurate, and are not official statements of any
            Institution or professional advice. You should confirm important
            information, such as deadlines, schedules, and requirements, with
            your Institution. You rely on such content at your own risk.
          </p>

          <h3>10. Intellectual Property</h3>
          <p>
            The Service, including its software, design, text, graphics, and
            logos, and all related intellectual property rights, belong to SCA
            or its licensors. Subject to these Terms, we grant you a limited,
            revocable, non-exclusive, non-transferable, non-sublicensable
            license to use the Service for your personal, non-commercial use.
            You may not copy, modify, distribute, sell, lease, reverse engineer,
            or create derivative works of any part of the Service except as
            permitted by law.
          </p>

          <h3>11. Suspension and Termination</h3>
          <p>
            We may suspend or terminate your access to the Service at any time,
            with or without notice, for any reason, including a violation of
            these Terms. You may deactivate your account through your profile
            settings. A deactivated account may be restored by logging in within
            30 days, and account data may be permanently deleted at any time
            after one year. Sections that by their nature should survive
            termination will survive, including Sections 3.6, 6, 10, and 12
            through 17.
          </p>

          <h3>12. Disclaimer of Warranties</h3>
          <p>
            THE SERVICE IS PROVIDED "AS IS" AND "AS AVAILABLE," WITHOUT
            WARRANTIES OF ANY KIND, WHETHER EXPRESS, IMPLIED, OR STATUTORY,
            INCLUDING IMPLIED WARRANTIES OF MERCHANTABILITY, FITNESS FOR A
            PARTICULAR PURPOSE, TITLE, AND NON-INFRINGEMENT. WE DO NOT WARRANT
            THAT THE SERVICE WILL BE UNINTERRUPTED, SECURE, OR ERROR-FREE, OR
            THAT ANY CONTENT WILL BE ACCURATE OR RELIABLE.
          </p>

          <h3>13. Limitation of Liability</h3>
          <p>
            TO THE MAXIMUM EXTENT PERMITTED BY LAW, SCA AND ITS TEAM MEMBERS,
            CONTRIBUTORS, AND AFFILIATES WILL NOT BE LIABLE FOR ANY INDIRECT,
            INCIDENTAL, SPECIAL, CONSEQUENTIAL, EXEMPLARY, OR PUNITIVE DAMAGES,
            OR FOR ANY LOSS OF DATA, PROFITS, OR GOODWILL, ARISING OUT OF OR
            RELATED TO THE SERVICE OR THESE TERMS, EVEN IF ADVISED OF THE
            POSSIBILITY OF SUCH DAMAGES. OUR TOTAL AGGREGATE LIABILITY FOR ALL
            CLAIMS RELATING TO THE SERVICE WILL NOT EXCEED ONE HUNDRED U.S.
            DOLLARS (US $100). SOME JURISDICTIONS DO NOT ALLOW CERTAIN
            LIMITATIONS, SO SOME OF THE ABOVE MAY NOT APPLY TO YOU.
          </p>

          <h3>14. Indemnification</h3>
          <p>
            You agree to defend, indemnify, and hold harmless SCA and its team
            members, contributors, and affiliates from any claims, liabilities,
            damages, losses, and expenses (including reasonable attorneys' fees)
            arising out of or related to your User Content, your use of the
            Service, or your violation of these Terms or of any law or
            third-party right.
          </p>

          <h3>15. Governing Law and Venue</h3>
          <p>
            These Terms are governed by the laws of the State of Kansas, without
            regard to its conflict-of-law rules. Before filing a claim, you
            agree to contact us and try to resolve the dispute informally for at
            least 30 days. Any dispute that is not resolved will be brought
            exclusively in the state or federal courts located in Sedgwick
            County, Kansas, and you consent to their personal jurisdiction.
          </p>

          <h3>16. Changes to These Terms</h3>
          <p>
            We may modify these Terms and the Privacy Policy at any time, in our
            sole discretion, and changes take effect when posted on this page.
            We may, but are not required to, communicate changes to you
            explicitly, and the "Last modified" date above shows the current
            version. It is your responsibility to review this page periodically.
            Your continued use of the Service after changes are posted
            constitutes your acceptance of the updated Terms and all policies
            contained within them. If you do not agree to a change, you must
            stop using the Service and may deactivate your account.
          </p>

          <h3>17. General</h3>
          <p>
            These Terms and the Privacy Policy are the entire agreement between
            you and SCA regarding the Service. If any provision is found
            unenforceable, the remaining provisions remain in effect. Our
            failure to enforce a provision is not a waiver. You may not assign
            these Terms without our written consent, and we may assign them
            freely. You consent to receive notices electronically.
          </p>

          <h3>18. Contact</h3>
          <p>
            Questions about these Terms:{" "}
            <a href="mailto:support@mail.sca-app.me">support@mail.sca-app.me</a>
          </p>
        </section>

        <section id="privacy-policy" aria-labelledby="pp-title">
          <h2 id="pp-title">Privacy Policy</h2>
          <p className={styles.meta}>
            Last modified:{" "}
            <time dateTime="2026-12-09T13:03:00-06:00">
              December 9, 2026, 1:03 PM CST
            </time>
          </p>

          <h3>1. Scope and Consent</h3>
          <p>
            This Privacy Policy explains what information SCA collects through
            the Service, how it is used, stored, and shared, and the choices
            available to you. By creating an account or using the Service, you
            consent to the practices described here.
          </p>

          <h3>2. Information We Collect</h3>
          <ul>
            <li>
              Account and profile information: username, name, date of birth,
              ZIP code or approximate location, institution, major, minor,
              degree level, and the interests you select or write.
            </li>
            <li>
              Authentication data: your password (stored only as a salted Argon2
              hash) and session records (stored only as hashes).
            </li>
            <li>
              Verification data: your school email address, one-time codes,
              results of single-sign-on (SSO) verification, and any enrollment
              document you upload for manual review.
            </li>
            <li>
              Content you submit: reviews, ratings, votes, appointment requests,
              chat messages, and similar content.
            </li>
            <li>
              Technical data: IP address, browser and device information,
              timestamps, and records used for security and rate limiting.
            </li>
          </ul>

          <h3>3. How We Use Information</h3>
          <p>
            We use your information to create and secure your account; verify
            your student status; provide features such as the dashboard,
            reviews, messaging, appointments, chatbot, and recommendations;
            communicate with you, including by email for verification codes and
            password resets; prevent fraud, abuse, and policy violations; and
            maintain and improve the Service.
          </p>

          <h3>4. Data Storage and Retention</h3>
          <p>
            You agree to SCA's data storage practices, including the storage of
            any data you enter into the Service or select in the Service. Your
            data is stored in our database for as long as your account is active
            and as needed for the purposes in this policy. Documents you upload
            for manual verification are deleted when the review is finished. If
            you deactivate your account, your data is retained so you can
            restore the account by logging in within 30 days. Account data may
            be permanently deleted at any time after one year. We may retain
            information longer where needed for security, legal compliance, or
            dispute resolution.
          </p>

          <h3>5. Authentication, Verification, and Third-Party Processing</h3>
          <p>
            You agree to the authentication and verification methods used by the
            Service, including the processing and storage of data by third
            parties. These providers process information under their own terms
            and privacy policies, and may receive only the information needed to
            perform their function:
          </p>
          <ul>
            <li>
              Mailjet: sends verification codes, password reset links, and
              similar email.
            </li>
            <li>studid: provides SSO-based student verification.</li>
            <li>
              College Scorecard and API Ninjas: provide institution search and
              institution identity matching.
            </li>
            <li>
              Cloudflare: provides DNS, content delivery, and security
              protection.
            </li>
            <li>
              Oracle Cloud Infrastructure: hosts the Service and its database.
            </li>
            <li>
              RateMyProfessors: supplies live professor ratings displayed in the
              Service.
            </li>
          </ul>

          <h3>6. Sharing and Disclosure</h3>
          <p>
            We do not sell your personal information. We share it only (a) with
            the service providers listed above and other vendors that help us
            operate the Service; (b) with other users, to the extent you choose
            to post or send content (for example reviews and chat messages are
            visible to their intended audience); (c) when we believe in good
            faith that disclosure is required by law, legal process, or
            government request, or is needed to protect the rights, safety, or
            security of users, SCA, or others; and (d) in connection with a
            merger, sale, or transfer of the Service.
          </p>

          <h3>7. Cookies and Local Storage</h3>
          <p>
            We use a secure, HttpOnly cookie to keep you signed in, and browser
            local storage to remember preferences such as your theme. The
            Service does not use these for third-party advertising.
          </p>

          <h3>8. Security</h3>
          <p>
            We use reasonable administrative and technical safeguards, including
            password hashing, hashed session tokens, access controls, and rate
            limiting. No method of transmission or storage is completely secure,
            and we cannot guarantee absolute security.
          </p>

          <h3>9. Your Choices</h3>
          <p>
            You can update profile information and interests in your profile and
            can deactivate your account there. To ask about your data, including
            access or deletion, contact us at the address below. We will respond
            as required by applicable law.
          </p>

          <h3>10. Children and Location</h3>
          <p>
            The Service is not directed to anyone under 14, and we do not
            knowingly collect information from them. If we learn that we have,
            we will delete it. The Service is intended for users in the United
            States, and information may be processed and stored in the United
            States. SCA is not an educational institution, and information you
            provide to SCA is not an education record held by your Institution.
          </p>

          <h3>11. Changes to This Policy</h3>
          <p>
            We may update this Privacy Policy at any time, and changes take
            effect when posted on this page. We may, but are not required to,
            communicate changes to you explicitly. Your continued use of the
            Service constitutes acceptance of the updated policy and all
            policies contained within it.
          </p>

          <h3>12. Contact</h3>
          <p>
            Privacy questions:{" "}
            <a href="mailto:support@mail.sca-app.me">support@mail.sca-app.me</a>
          </p>
        </section>
      </main>
    </div>
  );
}
