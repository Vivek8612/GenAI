# Accessibility Standard

## Target

All customer facing interfaces meet WCAG 2.2 level AA.

All customer facing interfaces developed or maintained by the company must comply with the Web Content Accessibility Guidelines (WCAG) version 2.2 at level AA. This requirement applies to websites, mobile applications, kiosks, and any other digital platforms through which customers interact with the company’s services or information. Compliance ensures that these interfaces are accessible to users with a wide range of disabilities, including visual, auditory, physical, speech, cognitive, language, learning, and neurological disabilities.

The development team is responsible for designing and implementing interfaces that meet these standards. During the design phase, accessibility considerations must be integrated alongside usability and functionality requirements. Before any new interface or significant update is released, it must undergo an accessibility audit conducted by a qualified assessor. This audit will verify conformance to WCAG 2.2 level AA criteria and identify any issues that need to be addressed.

If the audit reveals non-compliance, the development team must prioritise remediation efforts and resubmit the interface for reassessment. Documentation of the audit results and any corrective actions taken must be maintained and made available to relevant stakeholders. In exceptional cases where full compliance is not immediately achievable, a formal exception request must be submitted to the accessibility governance committee, outlining the reasons and a plan for achieving compliance within an agreed timeframe.

All customer facing interfaces developed or maintained by the company are required to meet the Web Content Accessibility Guidelines (WCAG) version 2.2 at level AA. This applies to all digital platforms through which customers access the company’s services or information, including websites, mobile applications, and kiosks. The purpose of this requirement is to ensure that these interfaces are accessible to users with a variety of disabilities, such as visual, auditory, physical, speech, cognitive, language, learning, and neurological impairments.

The responsibility for designing and implementing accessible interfaces lies with the development team. Accessibility considerations must be incorporated during the design phase alongside other key requirements such as usability and functionality. Prior to the release of any new interface or significant update, the interface must undergo an accessibility audit. This audit is to be conducted by a qualified assessor who will verify that the interface conforms to WCAG 2.2 level AA standards and will highlight any areas that require improvement.

Should the audit identify any non-compliance issues, the development team is required to address these promptly. Remediation efforts must be prioritised and, once completed, the interface must be resubmitted for a follow-up assessment. Records of the audit findings and any corrective actions taken must be documented and made accessible to relevant stakeholders to ensure transparency and accountability.

In cases where full compliance cannot be achieved immediately, the development team must submit a formal exception request to the accessibility governance committee. This request must clearly explain the reasons for non-compliance and include a detailed plan for achieving compliance within an agreed timeframe. The committee will review the request and provide guidance on the necessary steps to resolve the issue.

## Testing

Accessibility checks run in the build pipeline and are a release gate.

Accessibility checks are integrated into the build pipeline and must be completed successfully before any software release can proceed. These checks are automated tests designed to verify that the product meets the required accessibility standards. The build pipeline will automatically trigger these tests each time new code is committed.

If the accessibility checks identify any issues, the build will fail, preventing the release from moving forward. Developers are responsible for reviewing the test results, addressing any accessibility defects, and resubmitting the code for testing. Only when all accessibility checks pass without errors will the release be permitted.

In exceptional cases where the accessibility checks fail due to environmental or technical issues unrelated to the code, the release manager may escalate the matter to the accessibility compliance team. They will investigate and provide guidance on whether the release can proceed or if further action is required. Documentation of all accessibility test results and any exceptions must be maintained for audit purposes.

Accessibility checks are incorporated into the build pipeline and serve as a mandatory release gate. Each time new code is committed, the build pipeline automatically initiates these checks to ensure the software complies with established accessibility standards. The process is fully automated to provide consistent and objective verification of accessibility requirements.

Should any accessibility issues be detected during these checks, the build will fail, effectively halting the release process. It is then the responsibility of the developers to examine the test results, identify the accessibility defects, and make the necessary corrections. Once the issues have been resolved, the code must be resubmitted for another round of accessibility testing.

Only when all accessibility checks have been completed successfully, with no errors reported, will the release be authorised to proceed. In cases where the checks fail due to environmental or technical problems unrelated to the code itself, the release manager has the authority to escalate the issue to the accessibility compliance team. This team will assess the situation and advise on whether the release can continue or if additional measures are needed.

All results from the accessibility tests, including any exceptions or escalations, must be thoroughly documented. This documentation is essential for audit purposes and helps maintain a clear record of compliance throughout the software development lifecycle.
